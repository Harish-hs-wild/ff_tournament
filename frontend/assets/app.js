// ======================================================
// COMMON HELPER FUNCTIONS
// ======================================================

const $ = selector => document.querySelector(selector);


// ======================================================
// ESCAPE HTML
// ======================================================

const entities = {

    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;"

};

function esc(value) {

    return String(value ?? "—").replace(

        /[&<>"']/g,

        character => entities[character]

    );

}


// ======================================================
// FORMAT DATE AND TIME IN IST
// ======================================================

const clock = new Intl.DateTimeFormat("en-IN", {

    timeZone: "Asia/Kolkata",

    dateStyle: "medium",

    timeStyle: "short",

    hour12: true

});


function when(value) {

    const date = new Date(value);

    if (!value || !Number.isFinite(date.getTime())) {

        return "—";

    }

    return clock.format(date);

}


// ======================================================
// FORMAT NUMBERS
// ======================================================

const pad = number => {

    return String(number).padStart(2, "0");

};


// ======================================================
// DISPLAY ERROR MESSAGE
// ======================================================

function showError(message) {

    const box = $("#page-error");

    if (!box) {

        window.alert(message);

        return;

    }

    box.textContent = message;

    box.hidden = false;

}


// ======================================================
// FETCH JSON DATA FROM FASTAPI
// ======================================================

async function getJSON(url) {

    const response = await fetch(url, {

        method: "GET",

        credentials: "same-origin",

        cache: "no-store",

        headers: {

            "Accept": "application/json"

        }

    });


    // Session expired

    if (response.status === 401) {

        window.location.replace("/login");

        throw new Error("Please sign in again.");

    }


    const data = await response.json().catch(
        () => null
    );


    if (!response.ok || !data) {

        throw new Error(

            data?.detail ||
            `Request failed (${response.status}).`

        );

    }


    return data;

}


// ======================================================
// SIDEBAR NAVIGATION
// ======================================================

function setupSidebar() {

    const sidebar = $("#sidebar");

    const toggle = $("#toggle-sidebar");

    const overlay = $("#overlay");

    const closeButton = $("#close-sidebar");


    if (!sidebar || !toggle) {

        return;

    }


    const mobile = window.matchMedia(
        "(max-width:760px)"
    );


    // Open or close sidebar

    function setOpen(open) {

        document.body.classList.toggle(

            "nav-open",

            mobile.matches && open

        );


        document.body.classList.toggle(

            "sidebar-hidden",

            !mobile.matches && !open

        );


        sidebar.inert = !open;


        toggle.setAttribute(

            "aria-expanded",

            String(open)

        );


        if (overlay) {

            overlay.hidden = !(
                mobile.matches && open
            );

        }

    }


    // Toggle sidebar

    toggle.onclick = () => {

        setOpen(

            toggle.getAttribute(
                "aria-expanded"
            ) !== "true"

        );

    };


    // Close sidebar

    closeButton?.addEventListener(

        "click",

        () => setOpen(false)

    );


    // Close sidebar on overlay click

    overlay?.addEventListener(

        "click",

        () => setOpen(false)

    );


    // Handle screen resizing

    mobile.addEventListener("change", () => {

        setOpen(!mobile.matches);

    });


    // Close sidebar using Escape key

    document.addEventListener("keydown", event => {

        if (

            mobile.matches &&

            event.key === "Escape"

        ) {

            setOpen(false);

        }

    });


    // Initialize sidebar

    setOpen(!mobile.matches);

}


// ======================================================
// LOGOUT
// ======================================================

async function logout(event) {

    event.preventDefault();

    const button = event.currentTarget;

    button.disabled = true;


    try {

        // Get current CSRF token

        const data = await getJSON("/auth/csrf");


        if (!data.csrf_token) {

            throw new Error(
                "Refresh the page and try again."
            );

        }


        // Send logout request

        const response = await fetch(

            "/auth/logout",

            {

                method: "POST",

                credentials: "same-origin",

                body: new URLSearchParams({

                    csrf_token: data.csrf_token

                })

            }

        );


        if (!response.ok) {

            throw new Error(
                "Sign out failed. Please try again."
            );

        }


        window.location.replace("/login");


    } catch (error) {

        button.disabled = false;

        showError(error.message);

    }

}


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

const opts = values => {

    return values.map(value => `

        <option value="${esc(value)}">

            ${esc(value)}

        </option>

    `).join("");

};


// ======================================================
// INDIVIDUAL MATCH MAP DROPDOWN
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

        (_, index) => index + 1

    );


    const minutes = Array.from(

        { length: 60 },

        (_, index) => pad(index)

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


                <!-- MATCH START TIME -->

                <div>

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

                </div>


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


            <!-- INDIVIDUAL MATCH MAPS -->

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


    const input = editor.querySelector(
        '[name="count"]'
    );


    const box = editor.querySelector(
        ".match-maps"
    );


    if (!input || !box) {

        return;

    }


    const count = input.valueAsNumber;


    // Validate number of matches

    if (

        !Number.isInteger(count) ||

        count < 1 ||

        count > 100

    ) {

        return;

    }


    // Generate additional map dropdowns

    while (box.children.length < count) {

        const matchNumber = box.children.length + 1;

        box.insertAdjacentHTML(

            "beforeend",

            mapField(matchNumber)

        );

    }


    // Preserve previously selected maps

    [...box.children].forEach((label, index) => {

        const hide = index >= count;

        label.hidden = hide;

        label.style.display = hide ? "none" : "";


        const select = label.querySelector(
            "select"
        );

        select.disabled = hide;

    });

}


// ======================================================
// READ ROUND CONFIGURATION
// ======================================================

function readRound(el) {

    const editor =

        el.closest(".round-editor") ||

        el.querySelector(".round-editor");


    if (!editor) {

        throw new Error(
            "Round configuration not found."
        );

    }


    // Read input values

    const get = key => {

        return editor.querySelector(

            `[name="${key}"]`

        ).value;

    };


    const name = get("name").trim();

    const date = get("date");

    const count = Number(get("count"));

    const gap = Number(get("gap"));

    const hour = Number(get("hour"));

    const minute = get("minute");

    const period = get("period");


    // ==============================================
    // VALIDATE ROUND NAME
    // ==============================================

    if (!name) {

        throw new Error(
            "Enter the round name."
        );

    }


    // ==============================================
    // VALIDATE MATCH DATE
    // ==============================================

    if (!date) {

        throw new Error(
            "Select the match date."
        );

    }


    // ==============================================
    // VALIDATE NUMBER OF MATCHES
    // ==============================================

    if (

        !Number.isInteger(count) ||

        count < 1 ||

        count > 100

    ) {

        throw new Error(
            "Number of matches must be between 1 and 100."
        );

    }


    // ==============================================
    // VALIDATE MATCH INTERVAL
    // ==============================================

    if (

        !Number.isInteger(gap) ||

        gap < 1 ||

        gap > 1440

    ) {

        throw new Error(
            "Interval must be between 1 and 1440 minutes."
        );

    }


    // ==============================================
    // CONVERT 12-HOUR TIME TO 24-HOUR TIME
    // ==============================================

    const convertedHour = (

        hour % 12

    ) + (

        period === "PM" ? 12 : 0

    );


    // ==============================================
    // CONVERT IST TO UTC
    // ==============================================

    const start = Date.parse(

        `${date}T${pad(convertedHour)}:${minute}:00+05:30`

    );


    if (!Number.isFinite(start)) {

        throw new Error(
            "Invalid match date or time."
        );

    }


    // ==============================================
    // SYNCHRONIZE MAP DROPDOWNS
    // ==============================================

    syncMaps(editor);


    const selectedMaps = [

        ...editor.querySelectorAll(
            ".match-maps select:enabled"
        )

    ];


    if (selectedMaps.length !== count) {

        throw new Error(

            "Map selection count does not match " +
            "the number of matches."

        );

    }


    // ==============================================
    // GENERATE MATCHES
    // ==============================================

    const matches = selectedMaps.map(

        (select, index) => {

            const selectedMap = select.value;


            if (!maps.includes(selectedMap)) {

                throw new Error(

                    `Select a valid map for Match ${index + 1}.`

                );

            }


            const matchTime = new Date(

                start + index * gap * 60000

            );


            return {

                map: selectedMap,

                starts_at: matchTime.toISOString()

            };

        }

    );


    // Return round data

    return {

        name: name,

        matches: matches

    };

}


// ======================================================
// LIVE TOURNAMENT SCHEDULE PREVIEW
// ======================================================

function previewRounds() {

    const box = $("#schedule-preview");


    if (!box) {

        return;

    }


    const editors = document.querySelectorAll(

        "#round-editors .round-editor"

    );


    box.innerHTML = [...editors].map(

        (editor, roundIndex) => {

            let round;


            try {

                round = readRound(editor);

            } catch {

                return "";

            }


            const rows = round.matches.map(

                (match, index) => `

                    <tr>

                        <td>

                            Match ${index + 1}

                        </td>

                        <td>

                            ${esc(when(match.starts_at))}

                        </td>

                        <td>

                            ${esc(match.map)}

                        </td>

                    </tr>

                `

            ).join("");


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

                                ${round.matches.length} matches

                            </p>

                        </div>

                    </div>


                    <div class="table-wrap">

                        <table>

                            <thead>

                                <tr>

                                    <th>Match</th>

                                    <th>Start (IST)</th>

                                    <th>Map</th>

                                </tr>

                            </thead>

                            <tbody>

                                ${rows}

                            </tbody>

                        </table>

                    </div>

                </section>

            `;

        }

    ).join("");

}


// ======================================================
// DETECT ROUND INPUT CHANGES
// ======================================================

function onRoundChange(event) {

    const editor = event.target.closest(
        ".round-editor"
    );


    if (!editor) {

        return;

    }


    if (event.target.name === "count") {

        syncMaps(editor);

    }


    previewRounds();

}


document.addEventListener(

    "input",

    onRoundChange

);


document.addEventListener(

    "change",

    onRoundChange

);


// ======================================================
// RESET MAP DROPDOWNS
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
// COMMON TABLE RENDERING
// ======================================================

function renderRows(

    id,

    items,

    emptyMessage,

    render

) {

    const tbody = document.getElementById(id);


    if (!tbody) {

        return;

    }


    const columnCount = tbody

        .closest("table")

        .querySelectorAll("thead th")

        .length;


    if (!items.length) {

        tbody.innerHTML = `

            <tr>

                <td
                    colspan="${columnCount}"
                    class="empty"
                >

                    ${esc(emptyMessage)}

                </td>

            </tr>

        `;

        return;

    }


    tbody.innerHTML = items.map(render).join("");

}


// ======================================================
// PLAYER DASHBOARD - UPCOMING MATCHES
// ======================================================

function upcomingRows(data) {

    renderRows(

        "upcoming",

        data,

        "No upcoming matches found.",

        match => {

            const published =

                match.room_status === "published";


            // Room availability

            const roomStatus = published

                ? `

                    <span class="badge published">

                        Published

                    </span>

                `

                : `

                    <span class="badge pending">

                        Pending

                    </span>

                `;


            // Room action

            const action = published

                ? `

                    <a
                        class="btn secondary"
                        href="player-credentials.html?match=${encodeURIComponent(match.id)}"
                    >

                        View credentials

                    </a>

                `

                : `

                    <span class="muted">

                        Awaiting room

                    </span>

                `;


            return `

                <tr>

                    <td>

                        ${esc(match.tournament_name)}

                    </td>

                    <td>

                        ${esc(match.round_name)}

                    </td>

                    <td>

                        ${esc(match.group_name)}

                    </td>

                    <td>

                        <strong>

                            ${esc(match.lobby_slot)}

                        </strong>

                    </td>

                    <td>

                        Match ${esc(match.number)}

                    </td>

                    <td>

                        ${esc(when(match.starts_at))}

                    </td>

                    <td>

                        ${esc(match.map)}

                    </td>

                    <td>

                        ${roomStatus}

                    </td>

                    <td>

                        ${action}

                    </td>

                </tr>

            `;

        }

    );

}


// ======================================================
// PLAYER DASHBOARD - ACTIVE BOOKINGS
// ======================================================

function activeBookingRows(data) {

    renderRows(

        "my-active",

        data,

        "No active bookings found.",

        booking => `

            <tr>

                <td>

                    ${esc(booking.tournament_name)}

                </td>

                <td>

                    <strong>

                        Slot ${esc(booking.slot)}

                    </strong>

                </td>

                <td>

                    ${esc(booking.team_name)}

                </td>

                <td>

                    <span class="badge confirmed">

                        ${esc(booking.status)}

                    </span>

                </td>

                <td>

                    <a
                        class="btn secondary"
                        href="player-tournament.html?tournament=${encodeURIComponent(booking.tournament_id)}"
                    >

                        Schedule

                    </a>

                </td>

            </tr>

        `

    );

}


// ======================================================
// LOAD PLAYER DASHBOARD
// ======================================================

async function loadPlayerDashboard() {

    try {

        // Hide previous error

        const errorBox = $("#page-error");

        if (errorBox) {

            errorBox.hidden = true;

        }


        // ==========================================
        // FETCH DATA FROM FASTAPI
        // ==========================================

        const data = await getJSON(

            "/api/v1/me/dashboard"

        );


        // ==========================================
        // VALIDATE API RESPONSE
        // ==========================================

        if (

            !data.metrics ||

            !Array.isArray(data.upcoming_matches) ||

            !Array.isArray(data.active_bookings)

        ) {

            throw new Error(

                "Unexpected dashboard response."

            );

        }


        // ==========================================
        // DASHBOARD STATISTICS
        // ==========================================

        const metrics = [

            "active_bookings",

            "upcoming_matches",

            "open_disputes"

        ];


        for (const key of metrics) {

            const element = document.getElementById(
                key
            );


            if (element) {

                element.textContent =

                    data.metrics[key] ?? 0;

            }

        }


        // ==========================================
        // DISPLAY UPCOMING MATCHES
        // ==========================================

        upcomingRows(

            data.upcoming_matches

        );


        // ==========================================
        // DISPLAY ACTIVE BOOKINGS
        // ==========================================

        activeBookingRows(

            data.active_bookings

        );


    } catch (error) {

        showError(error.message);


        renderRows(

            "upcoming",

            [],

            "Unable to load upcoming matches."

        );


        renderRows(

            "my-active",

            [],

            "Unable to load active bookings."

        );

    }

}


// ======================================================
// INITIALIZE SIDEBAR
// ======================================================

setupSidebar();


// ======================================================
// INITIALIZE LOGOUT
// ======================================================

$("#logout")?.addEventListener(

    "click",

    logout

);


// ======================================================
// INITIALIZE PLAYER DASHBOARD
// ======================================================

if (

    document.body.dataset.role === "player" &&

    document.body.dataset.page === "home"

) {

    loadPlayerDashboard();

}