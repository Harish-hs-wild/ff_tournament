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

// ======================================================
// ADMIN ROUNDS AND MATCHES
// ======================================================

async function initializeAdminRounds() {

    const select = $("#tournament-select");

    const roundList = $("#round-list");

    const form = $("#add-round-form");

    const editorBox = $("#new-round");

    const status = form.querySelector(".form-status");

    const submit = form.querySelector(
        '[type="submit"]'
    );


    let currentTournament = null;

    let requestNumber = 0;

    let saving = false;


    // ==================================================
    // GENERATE ROUND CREATION FORM
    // ==================================================

    function createRoundForm(maxTeams) {

        editorBox.innerHTML = `

            <div class="fields">

                <label>

                    Number of participating squads

                    <input
                        name="teams"
                        type="number"
                        min="1"
                        max="${esc(maxTeams)}"
                        value="${Math.min(maxTeams, 12)}"
                        required
                    >

                </label>

            </div>

            ${roundEditor(false)}

        `;

    }


    // ==================================================
    // DISPLAY SQUAD ALLOCATION
    // ==================================================

    function renderSquads(group) {

        if (!group.squads.length) {

            return `

                <div class="empty">

                    No squads assigned to this group.

                </div>

            `;

        }


        return `

            <div class="table-wrap">

                <table>

                    <thead>

                        <tr>

                            <th>Tournament slot</th>

                            <th>Squad</th>

                            <th>Captain</th>

                            <th>Qualification</th>

                        </tr>

                    </thead>

                    <tbody>

                        ${group.squads.map(squad => `

                            <tr>

                                <td>

                                    Slot ${esc(squad.tournament_slot)}

                                </td>

                                <td>

                                    <strong>

                                        ${esc(squad.team_name)}

                                    </strong>

                                </td>

                                <td>

                                    ${esc(squad.captain)}

                                </td>

                                <td>

                                    <span class="badge">

                                        ${esc(squad.qualification_status)}

                                    </span>

                                </td>

                            </tr>

                        `).join("")}

                    </tbody>

                </table>

            </div>

        `;

    }


    // ==================================================
    // DISPLAY INDIVIDUAL MATCH LOBBY SLOTS
    // ==================================================

    function renderLobby(group, match) {

        const occupied = new Map();


        for (const squad of group.squads) {

            const seat = squad.seats?.[match.id];


            if (seat !== undefined && seat !== null) {

                occupied.set(

                    Number(seat),

                    squad

                );

            }

        }


        const rows = [];


        for (

            let number = 1;

            number <= group.capacity;

            number++

        ) {

            const squad = occupied.get(number);


            rows.push(`

                <tr>

                    <td>

                        <strong>

                            Slot ${String(number).padStart(2, "0")}

                        </strong>

                    </td>

                    <td>

                        ${squad ? esc(squad.team_name) : "—"}

                    </td>

                    <td>

                        ${squad ? esc(squad.captain) : "—"}

                    </td>

                    <td>

                        ${

                            squad

                            ? `

                                <span class="badge confirmed">

                                    Assigned

                                </span>

                            `

                            : `

                                <span class="badge">

                                    Unassigned

                                </span>

                            `

                        }

                    </td>

                </tr>

            `);

        }


        return `

            <div class="panel-head">

                <div>

                    <h3>

                        Match ${esc(match.number)}
                        lobby

                    </h3>

                    <p>

                        ${occupied.size} of
                        ${esc(group.capacity)}
                        slots assigned ·

                        ${group.capacity - occupied.size}
                        unassigned

                    </p>

                </div>

            </div>


            <div class="table-wrap">

                <table>

                    <thead>

                        <tr>

                            <th>Lobby slot</th>

                            <th>Squad</th>

                            <th>Captain</th>

                            <th>Status</th>

                        </tr>

                    </thead>

                    <tbody>

                        ${rows.join("")}

                    </tbody>

                </table>

            </div>

        `;

    }


    // ==================================================
    // DISPLAY MATCH SCHEDULE
    // ==================================================

    function renderMatches(group, tournamentId) {

        if (!group.matches.length) {

            return `

                <div class="empty">

                    No matches configured.

                </div>

            `;

        }


        return `

            <div class="table-wrap">

                <table>

                    <thead>

                        <tr>

                            <th>Match</th>

                            <th>Start (IST)</th>

                            <th>Map</th>

                            <th>Status</th>

                            <th>Room</th>

                            <th>Actions</th>

                        </tr>

                    </thead>

                    <tbody>

                        ${group.matches.map(match => `

                            <tr>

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

                                    <span class="badge">

                                        ${esc(match.status)}

                                    </span>

                                </td>

                                <td>

                                    ${

                                        match.room_status === "published"

                                        ? `

                                            <span class="badge published">

                                                Published

                                            </span>

                                        `

                                        : `

                                            <span class="badge pending">

                                                Pending

                                            </span>

                                        `

                                    }

                                </td>

                                <td>

                                    <div class="table-actions">

                                        <button
                                            type="button"
                                            class="btn secondary"
                                            data-lobby-match="${esc(match.id)}"
                                            data-lobby-group="${esc(group.id)}"
                                        >

                                            View lobby

                                        </button>


                                        <a
                                            class="btn secondary"
                                            href="admin-rooms.html?tournament=${encodeURIComponent(tournamentId)}&match=${encodeURIComponent(match.id)}"
                                        >

                                            Room

                                        </a>


                                        <a
                                            class="btn secondary"
                                            href="admin-results.html?tournament=${encodeURIComponent(tournamentId)}&match=${encodeURIComponent(match.id)}"
                                        >

                                            Results

                                        </a>

                                    </div>

                                </td>

                            </tr>

                        `).join("")}

                    </tbody>

                </table>

            </div>

        `;

    }


    // ==================================================
    // DISPLAY GROUPS
    // ==================================================

    function renderGroup(group, tournamentId) {

        return `

            <section class="round-card">

                <div class="section-heading">

                    <div>

                        <h3>

                            ${esc(group.name)}

                        </h3>

                        <p>

                            ${esc(group.assigned)}
                            of
                            ${esc(group.capacity)}
                            squads assigned

                        </p>

                    </div>

                    <span class="badge">

                        ${esc(group.matches.length)}
                        matches

                    </span>

                </div>


                <!-- Assigned squads -->

                <h3 class="subheading">

                    Assigned squads

                </h3>

                ${renderSquads(group)}


                <!-- Match schedule -->

                <h3 class="subheading">

                    Match schedule

                </h3>

                ${renderMatches(group, tournamentId)}


                <!-- Individual lobby details -->

                <div
                    id="lobby-group-${esc(group.id)}"
                    hidden
                ></div>

            </section>

        `;

    }


    // ==================================================
    // DISPLAY ROUNDS
    // ==================================================

    function renderRounds(data) {

        if (!data.rounds.length) {

            roundList.innerHTML = `

                <section class="panel">

                    <div class="empty">

                        No rounds available.

                    </div>

                </section>

            `;

            return;

        }


        roundList.innerHTML = `

            <!-- Tournament statistics -->

            <div class="stats">

                <section class="stat">

                    <span>Total rounds</span>

                    <strong>

                        ${esc(data.total_rounds)}

                    </strong>

                </section>


                <section class="stat">

                    <span>Total groups</span>

                    <strong>

                        ${esc(data.total_groups)}

                    </strong>

                </section>


                <section class="stat">

                    <span>Total matches</span>

                    <strong>

                        ${esc(data.total_matches)}

                    </strong>

                </section>

            </div>


            <!-- Tournament rounds -->

            ${data.rounds.map(round => `

                <section class="panel">

                    <div class="panel-head">

                        <div>

                            <span class="muted">

                                Round ${esc(round.number)}

                            </span>

                            <h2>

                                ${esc(round.name)}

                            </h2>

                            <p>

                                ${esc(round.groups.length)}
                                groups

                                ${

                                    round.qualifying_teams != null

                                    ? `

                                        · ${esc(round.qualifying_teams)}
                                        squads advance

                                    `

                                    : ""

                                }

                            </p>

                        </div>


                        <span class="badge">

                            ${esc(round.status)}

                        </span>

                    </div>


                    ${

                        round.groups.length

                        ? round.groups.map(group =>

                            renderGroup(group, data.id)

                        ).join("")

                        : `

                            <div class="empty">

                                No groups configured.

                            </div>

                        `

                    }

                </section>

            `).join("")}

        `;

    }


    // ==================================================
    // VIEW INDIVIDUAL MATCH LOBBY
    // ==================================================

    roundList.addEventListener("click", event => {

        const button = event.target.closest(

            "[data-lobby-match]"

        );


        if (!button || !currentTournament) {

            return;

        }


        const matchId = Number(

            button.dataset.lobbyMatch

        );


        const groupId = Number(

            button.dataset.lobbyGroup

        );


        const group = currentTournament.rounds

            .flatMap(round => round.groups)

            .find(item => item.id === groupId);


        if (!group) {

            return;

        }


        const match = group.matches.find(

            item => item.id === matchId

        );


        if (!match) {

            return;

        }


        const container = document.getElementById(

            `lobby-group-${groupId}`

        );


        if (!container) {

            return;

        }


        // Collapse when clicking the same match

        if (

            !container.hidden &&

            container.dataset.matchId === String(matchId)

        ) {

            container.hidden = true;

            return;

        }


        container.innerHTML = renderLobby(

            group,

            match

        );


        container.dataset.matchId = String(matchId);

        container.hidden = false;


        container.scrollIntoView({

            behavior: "smooth",

            block: "nearest"

        });

    });


    // ==================================================
    // LOAD SELECTED TOURNAMENT
    // ==================================================

    async function loadRounds() {

        const tournamentId = select.value;

        const version = ++requestNumber;


        currentTournament = null;

        submit.disabled = true;

        editorBox.replaceChildren();

        status.textContent = "";


        const errorBox = $("#page-error");

        if (errorBox) {

            errorBox.hidden = true;

        }


        if (!tournamentId) {

            roundList.innerHTML = `

                <section class="panel">

                    <div class="empty">

                        Select a tournament to view rounds.

                    </div>

                </section>

            `;

            return false;

        }


        roundList.innerHTML = `

            <section class="panel">

                <div class="empty">

                    Loading rounds and matches…

                </div>

            </section>

        `;


        try {

            const data = await getJSON(

                `/api/v1/tournaments/${encodeURIComponent(tournamentId)}/rounds`

            );


            // Ignore outdated responses

            if (version !== requestNumber) {

                return false;

            }


            currentTournament = data;


            renderRounds(data);


            // Get capacity of the last round

            const previousRound = data.rounds.at(-1);


            const maxTeams = previousRound

                ? previousRound.groups.reduce(

                    (total, group) =>

                        total + Number(group.capacity),

                    0

                )

                : 0;


            if (

                data.status === "completed" ||

                data.status === "cancelled" ||

                previousRound?.status === "cancelled" ||

                maxTeams < 1

            ) {

                status.textContent =

                    "Additional rounds are unavailable.";

                submit.disabled = true;

            } else {

                createRoundForm(maxTeams);

                submit.disabled = false;

            }


            // Preserve selected tournament in URL

            const url = new URL(window.location.href);

            url.searchParams.set(

                "tournament",

                tournamentId

            );


            window.history.replaceState(

                null,

                "",

                url

            );


            return true;


        } catch (error) {

            if (version !== requestNumber) {

                return false;

            }


            roundList.innerHTML = `

                <section class="panel">

                    <div class="empty">

                        Unable to load tournament rounds.

                    </div>

                </section>

            `;


            showError(error.message);

            return false;

        }

    }


    // ==================================================
    // LOAD TOURNAMENT DROPDOWN
    // ==================================================

    async function loadTournaments() {

        submit.disabled = true;

        select.disabled = true;


        try {

            const tournaments = await getJSON(

                "/api/v1/tournaments/management/options"

            );


            select.replaceChildren();


            if (!tournaments.length) {

                select.add(

                    new Option(

                        "No tournaments available",

                        ""

                    )

                );


                roundList.innerHTML = `

                    <section class="panel">

                        <div class="empty">

                            Create a tournament first.

                        </div>

                    </section>

                `;

                return;

            }


            // Populate tournament dropdown

            for (const tournament of tournaments) {

                select.add(

                    new Option(

                        `${tournament.name} — #${tournament.id}`,

                        tournament.id

                    )

                );

            }


            // Read tournament ID from URL

            const params = new URLSearchParams(

                window.location.search

            );


            const requestedId = params.get(

                "tournament"

            );


            const exists = tournaments.some(

                tournament =>

                    String(tournament.id) === requestedId

            );


            if (exists) {

                select.value = requestedId;

            }


            select.disabled = false;

            await loadRounds();


        } catch (error) {

            showError(error.message);

        }

    }


    // ==================================================
    // TOURNAMENT SELECTION CHANGE
    // ==================================================

    select.addEventListener("change", loadRounds);


    // ==================================================
    // ADD NEW ROUND
    // ==================================================

    form.addEventListener("submit", async event => {

        event.preventDefault();


        if (

            saving ||

            !currentTournament ||

            submit.disabled ||

            !form.reportValidity()

        ) {

            return;

        }


        const tournamentId = currentTournament.id;

        let created = false;


        try {

            // Read round configuration

            const editor = editorBox.querySelector(

                ".round-editor"

            );


            const round = readRound(editor);


            const teams = Number(

                form.elements.namedItem("teams").value

            );


            if (

                !Number.isInteger(teams) ||

                teams < 1

            ) {

                throw new Error(

                    "Enter a valid number of squads."

                );

            }


            // Prevent duplicate submission

            saving = true;

            submit.disabled = true;

            select.disabled = true;


            status.textContent = "Creating round…";


            // Fetch CSRF token

            const token = await getJSON(

                "/auth/csrf"

            );


            if (!token.csrf_token) {

                throw new Error(

                    "Unable to verify your session."

                );

            }


            // Send round details to FastAPI

            const response = await fetch(

                `/api/v1/tournaments/${encodeURIComponent(tournamentId)}/rounds`,

                {

                    method: "POST",

                    credentials: "same-origin",

                    headers: {

                        "Content-Type": "application/json",

                        "X-CSRF-Token": token.csrf_token

                    },

                    body: JSON.stringify({

                        name: round.name,

                        teams: teams,

                        matches: round.matches

                    })

                }

            );


            if (response.status === 401) {

                window.location.replace("/login");

                return;

            }


            const result = await response.json().catch(

                () => null

            );


            if (!response.ok) {

                let message = "Unable to create round.";


                if (typeof result?.detail === "string") {

                    message = result.detail;

                } else if (Array.isArray(result?.detail)) {

                    message = result.detail.map(

                        item => item.msg

                    ).join(", ");

                }


                throw new Error(message);

            }


            created = true;


            // Reload updated tournament data

            const refreshed = await loadRounds();


            status.textContent = refreshed

                ? "Round created successfully."

                : "Round created. Refresh to view it.";


        } catch (error) {

            status.textContent = error.message;


        } finally {

            saving = false;

            select.disabled = false;


            if (!created) {

                submit.disabled = !currentTournament;

            }

        }

    });


    // ==================================================
    // INITIALIZE TOURNAMENT DATA
    // ==================================================

    await loadTournaments();

}


// ======================================================
// INITIALIZE ADMIN ROUNDS PAGE
// ======================================================

if (

    document.body.dataset.role === "admin" &&

    document.body.dataset.page === "rounds"

) {

    initializeAdminRounds().catch(error => {

        showError(error.message);

    });

}

// ======================================================
// ADMIN ROOM MANAGEMENT
// ======================================================

async function initializeAdminRooms() {

    const tournamentSelect = $("#tournament-select");

    const matchSelect = $("#match-select");

    const form = $("#room-form");

    const info = $("#room-info");

    const recipients = $("#recipients");

    const status = form.querySelector(".form-status");

    const submit = form.querySelector(
        '[type="submit"]'
    );


    const params = new URLSearchParams(
        window.location.search
    );


    let requestVersion = 0;

    let saving = false;

    let loadedMatch = null;


    // ==================================================
    // RESET ROOM FORM
    // ==================================================

    function resetRoom() {

        loadedMatch = null;

        form.reset();

        submit.disabled = true;

        status.textContent = "";

        info.textContent = "Select a match.";


        recipients.innerHTML = `

            <tr>

                <td colspan="4" class="empty">

                    Select a match.

                </td>

            </tr>

        `;

    }


    // ==================================================
    // DISPLAY ELIGIBLE RECIPIENTS
    // ==================================================

    function renderRecipients(rows) {

        if (!rows.length) {

            recipients.innerHTML = `

                <tr>

                    <td colspan="4" class="empty">

                        No eligible recipients found.

                    </td>

                </tr>

            `;

            return;

        }


        recipients.innerHTML = rows.map(row => `

            <tr>

                <td>

                    ${esc(row.team_name)}

                </td>

                <td>

                    ${esc(row.email)}

                </td>

                <td>

                    <span class="badge">

                        ${esc(
                            row.delivery_status.replaceAll("_", " ")
                        )}

                    </span>

                </td>

                <td>

                    ${esc(when(row.updated_at))}

                </td>

            </tr>

        `).join("");

    }


    // ==================================================
    // LOAD ROOM DETAILS
    // ==================================================

    async function loadRoom() {

        const matchId = matchSelect.value;

        const version = ++requestVersion;

        resetRoom();


        if (!matchId) {

            return false;

        }


        info.textContent = "Loading room information…";


        try {

            const data = await getJSON(

                `/api/v1/matches/${encodeURIComponent(matchId)}/room`

            );


            if (version !== requestVersion) {

                return false;

            }


            const room = data.room;

            const match = data.match;


            renderRecipients(data.recipients);


            // Existing room

            if (room?.is_published) {

                form.elements.room_id.value = room.room_id;


                info.innerHTML = `

                    <h3>Room published</h3>

                    <p>

                        ${esc(match.group_name)}
                        · Match ${esc(match.match_number)}

                    </p>

                    <p>

                        Room ID
                        <strong>${esc(room.room_id)}</strong>

                    </p>

                    <p>

                        Published
                        ${esc(when(room.published_at))}

                    </p>

                    <p>

                        Version ${esc(room.version)}

                    </p>

                    <span class="badge published">

                        Published

                    </span>

                `;


                submit.textContent = "Update room";


            } else {

                info.innerHTML = `

                    <h3>Room pending</h3>

                    <p>

                        ${esc(match.group_name)}
                        · Match ${esc(match.match_number)}

                    </p>

                    <p>

                        Map ${esc(match.map_name)}

                    </p>

                    <p>

                        ${esc(when(match.scheduled_at))}

                    </p>

                    <span class="badge pending">

                        Pending

                    </span>

                `;


                submit.textContent = "Publish room";

            }


            loadedMatch = matchId;


            submit.disabled = !(

                ["scheduled", "ongoing"].includes(
                    match.status
                ) &&

                ["scheduled", "ongoing"].includes(
                    match.round_status
                ) &&

                ["open", "closed", "ongoing"].includes(
                    match.tournament_status
                )

            );


            return true;


        } catch (error) {

            if (version === requestVersion) {

                showError(error.message);

                info.textContent =
                    "Unable to load room information.";

            }

            return false;

        }

    }


    // ==================================================
    // LOAD MATCHES
    // ==================================================

    async function loadMatches(preferredMatch = null) {

        const tournamentId = tournamentSelect.value;

        const version = ++requestVersion;


        resetRoom();

        matchSelect.replaceChildren();

        matchSelect.disabled = true;


        if (!tournamentId) {

            return;

        }


        try {

            const data = await getJSON(

                `/api/v1/tournaments/${encodeURIComponent(tournamentId)}/rounds`

            );


            if (version !== requestVersion) {

                return;

            }


            for (const round of data.rounds) {

                for (const group of round.groups) {

                    for (const match of group.matches) {

                        const label =

                            `${round.name} · ` +

                            `${group.name} · ` +

                            `Match ${match.number} · ` +

                            `${match.map} · ` +

                            `${when(match.starts_at)}`;


                        matchSelect.add(

                            new Option(

                                label,

                                match.id

                            )

                        );

                    }

                }

            }


            if (!matchSelect.options.length) {

                matchSelect.add(

                    new Option(

                        "No matches available",

                        ""

                    )

                );

                return;

            }


            matchSelect.disabled = false;


            if (

                preferredMatch &&

                [...matchSelect.options].some(

                    option => option.value === preferredMatch

                )

            ) {

                matchSelect.value = preferredMatch;

            }


            await loadRoom();


        } catch (error) {

            if (version === requestVersion) {

                showError(error.message);

            }

        }

    }


    // ==================================================
    // PUBLISH ROOM
    // ==================================================

    form.addEventListener("submit", async event => {

        event.preventDefault();


        if (

            saving ||

            submit.disabled ||

            !form.reportValidity()

        ) {

            return;

        }


        const matchId = matchSelect.value;


        if (!matchId || loadedMatch !== matchId) {

            status.textContent = "Select a valid match.";

            return;

        }


        const roomId = form.elements.room_id.value.trim();

        const password = form.elements.password.value;

        const notify = form.elements.notify.checked;


        if (!roomId || !password.trim()) {

            status.textContent =
                "Enter room ID and password.";

            return;

        }


        if (!window.confirm(

            "Publish these credentials to the assigned squads?"

        )) {

            return;

        }


        saving = true;

        submit.disabled = true;

        tournamentSelect.disabled = true;

        matchSelect.disabled = true;

        status.textContent = "Publishing room…";


        try {

            const token = await getJSON("/auth/csrf");


            const response = await fetch(

                `/api/v1/matches/${encodeURIComponent(matchId)}/room`,

                {

                    method: "PUT",

                    credentials: "same-origin",

                    headers: {

                        "Content-Type": "application/json",

                        "X-CSRF-Token": token.csrf_token

                    },

                    body: JSON.stringify({

                        room_id: roomId,

                        password: password,

                        notify: notify

                    })

                }

            );


            const result = await response.json();


            if (!response.ok) {

                throw new Error(

                    typeof result.detail === "string"

                        ? result.detail

                        : "Unable to publish room."

                );

            }


            form.elements.password.value = "";


            const refreshed = await loadRoom();


            status.textContent = refreshed

                ? `Room published. ${result.emails_queued} emails queued.`

                : "Room published. Refresh to view updated information.";


        } catch (error) {

            status.textContent = error.message;

            submit.disabled = false;


        } finally {

            saving = false;

            tournamentSelect.disabled = false;

            matchSelect.disabled = false;

        }

    });


    // ==================================================
    // DROPDOWN EVENTS
    // ==================================================

    tournamentSelect.addEventListener(

        "change",

        () => loadMatches()

    );


    matchSelect.addEventListener(

        "change",

        loadRoom

    );


    // ==================================================
    // LOAD TOURNAMENTS
    // ==================================================

    resetRoom();


    const tournaments = await getJSON(

        "/api/v1/tournaments/management/options"

    );


    tournamentSelect.replaceChildren();


    if (!tournaments.length) {

        tournamentSelect.add(

            new Option(

                "No tournaments available",

                ""

            )

        );

        return;

    }


    for (const tournament of tournaments) {

        tournamentSelect.add(

            new Option(

                `${tournament.name} — #${tournament.id}`,

                tournament.id

            )

        );

    }


    const selectedTournament = params.get(
        "tournament"
    );


    if (

        tournaments.some(

            item => String(item.id) === selectedTournament

        )

    ) {

        tournamentSelect.value = selectedTournament;

    }


    await loadMatches(

        params.get("match")

    );

}


// ======================================================
// PLAYER ROOM CREDENTIALS
// ======================================================

async function initializePlayerCredentials() {

    const tbody = $("#credential-list");


    const matches = await getJSON(

        "/api/v1/me/room-credentials"

    );


    if (!matches.length) {

        tbody.innerHTML = `

            <tr>

                <td colspan="7" class="empty">

                    No eligible matches found.

                </td>

            </tr>

        `;

        return;

    }


    tbody.innerHTML = matches.map(match => `

        <tr data-credential-match="${esc(match.match_id)}">

            <td>

                ${esc(match.tournament_name)}

            </td>

            <td>

                ${esc(match.round_name)}

                <br>

                ${esc(match.group_name)}

                · Match ${esc(match.number)}

                <br>

                <span class="muted">

                    ${esc(match.map)}

                </span>

            </td>

            <td>

                ${esc(when(match.starts_at))}

            </td>

            <td>

                <strong>

                    ${esc(match.slot)}

                </strong>

            </td>

            <td data-room-id>

                ${match.published ? "Hidden" : "Pending"}

            </td>

            <td data-room-password>

                ${match.published ? "••••••" : "—"}

            </td>

            <td>

                ${

                    match.published

                    ? `

                        <button
                            type="button"
                            class="btn secondary"
                            data-reveal="${esc(match.match_id)}"
                        >

                            Reveal

                        </button>

                    `

                    : `

                        <span class="badge pending">

                            Pending

                        </span>

                    `

                }

            </td>

        </tr>

    `).join("");


    // ==================================================
    // REVEAL AND HIDE CREDENTIALS
    // ==================================================

    tbody.addEventListener("click", async event => {

        const button = event.target.closest(

            "[data-reveal]"

        );


        if (!button || button.disabled) {

            return;

        }


        const row = button.closest("tr");

        const roomCell = row.querySelector(
            "[data-room-id]"
        );

        const passwordCell = row.querySelector(
            "[data-room-password]"
        );


        function hideCredentials() {

            roomCell.textContent = "Hidden";

            passwordCell.textContent = "••••••";

            button.textContent = "Reveal";

            button.dataset.visible = "false";

        }


        if (button.dataset.visible === "true") {

            clearTimeout(button.hideTimer);

            hideCredentials();

            return;

        }


        button.disabled = true;

        button.textContent = "Loading…";


        try {

            const matchId = button.dataset.reveal;


            const credentials = await getJSON(

                `/api/v1/me/room-credentials/${encodeURIComponent(matchId)}`

            );


            roomCell.textContent = credentials.room_id;

            passwordCell.textContent = credentials.password;


            button.textContent = "Hide";

            button.dataset.visible = "true";


            // Automatically hide after 30 seconds

            clearTimeout(button.hideTimer);

            button.hideTimer = setTimeout(

                hideCredentials,

                30000

            );


        } catch (error) {

            hideCredentials();

            showError(error.message);


        } finally {

            button.disabled = false;

        }

    });


    // Scroll to the selected match

    const selectedMatch = new URLSearchParams(

        window.location.search

    ).get("match");


    if (selectedMatch) {

        const row = [...tbody.rows].find(

            item =>

                item.dataset.credentialMatch === selectedMatch

        );


        row?.scrollIntoView({

            behavior: "smooth",

            block: "center"

        });

    }

}


// ======================================================
// INITIALIZE ADMIN ROOM PAGE
// ======================================================

if (

    document.body.dataset.role === "admin" &&

    document.body.dataset.page === "rooms"

) {

    initializeAdminRooms().catch(

        error => showError(error.message)

    );

}


// ======================================================
// INITIALIZE PLAYER CREDENTIALS PAGE
// ======================================================

if (

    document.body.dataset.role === "player" &&

    document.body.dataset.page === "credentials"

) {

    initializePlayerCredentials().catch(

        error => showError(error.message)

    );

}

// ======================================================
// COMMON POST AND PUT API HELPER
// ======================================================

async function saveJSON(url, method, body) {

    // Get CSRF token

    const token = await getJSON("/auth/csrf");

    if (!token.csrf_token) {

        throw new Error("Please sign in again.");

    }


    const response = await fetch(url, {

        method: method,

        credentials: "same-origin",

        headers: {

            "Content-Type": "application/json",

            "X-CSRF-Token": token.csrf_token

        },

        body: JSON.stringify(body)

    });


    const data = await response.json().catch(
        () => null
    );


    if (response.status === 401) {

        window.location.replace("/login");

        throw new Error("Session expired.");

    }


    if (!response.ok || !data) {

        const detail = data?.detail;

        throw new Error(

            Array.isArray(detail)

                ? detail.map(item => item.msg).join(" ")

                : detail || "Request failed. Refresh before retrying."

        );

    }


    return data;

}


// ======================================================
// ADMIN MATCH RESULTS
// ======================================================

async function initializeAdminResults() {

    const tournamentSelect = $("#tournament-select");

    const matchSelect = $("#match-select");

    const editor = $("#result-editor");

    const actions = $("#result-actions");

    const publishButton = $("#publish-results");

    const extractForm = $("#extract-form");


    const params = new URLSearchParams(
        window.location.search
    );


    let currentData = null;

    let requestVersion = 0;

    let saving = false;

    let requiredSelections = 0;


    // ==================================================
    // QUALIFICATION STATUS CONTAINER
    // ==================================================

    const qualificationBox = document.createElement(
        "section"
    );

    qualificationBox.className = "panel";

    qualificationBox.hidden = true;


    editor.closest(".panel").after(
        qualificationBox
    );


    actions.hidden = true;


    // ==================================================
    // DISABLE SCREENSHOT EXTRACTION
    // ==================================================

    if (extractForm) {

        extractForm.onsubmit = event => {

            event.preventDefault();

        };


        extractForm.querySelectorAll(

            "input, button"

        ).forEach(element => {

            element.disabled = true;

        });


        extractForm.querySelector(
            ".form-status"
        ).textContent =

            "AI extraction coming soon. Enter scores manually below.";

    }


    // ==================================================
    // RESET RESULT EDITOR
    // ==================================================

    function resetEditor() {

        currentData = null;

        qualificationBox.hidden = true;

        qualificationBox.replaceChildren();

        actions.hidden = true;

        $("#page-error").hidden = true;

        editor.textContent = "Loading…";

        return ++requestVersion;

    }


    // ==================================================
    // DISPLAY AUTOMATIC QUALIFICATION
    // ==================================================

    function displayQualification(data) {

        const messages = {

            waiting:
                "Waiting for all matches in this round.",

            completed:
                "Round qualification already completed.",

            cancelled:
                "This round has been cancelled.",

            unavailable:
                "Tournament unavailable.",

            no_next_round:
                "All matches completed. No next round configured.",

            missing_scores:
                "Some match results are missing or unverified.",

            check_next_round:
                "Check the next round groups, matches and capacity.",

            too_few_squads:
                "Too few eligible squads for the next round groups.",

            no_eligible_squads:
                "No eligible squads participated."

        };


        let html = `

            <div class="panel-head">

                <div>

                    <h2>
                        Round qualification
                    </h2>

                </div>

            </div>

        `;


        requiredSelections = 0;


        // ==============================================
        // SUCCESSFULLY QUALIFIED
        // ==============================================

        if (data?.state === "advanced") {

            html += `

                <div class="stats">

                    <section class="stat">

                        <span>
                            Qualified squads
                        </span>

                        <strong>

                            ${esc(data.qualified)}

                        </strong>

                    </section>


                    <section class="stat">

                        <span>
                            Next round
                        </span>

                        <strong>

                            ${esc(data.round)}

                        </strong>

                    </section>


                    <section class="stat">

                        <span>
                            Match assignments
                        </span>

                        <strong>

                            ${esc(data.assignments)}

                        </strong>

                    </section>

                </div>


                <p>

                    <span class="badge confirmed">

                        Qualification completed

                    </span>

                </p>


                <p>

                    ${esc(data.qualified)} squads have
                    automatically advanced to

                    <strong>

                        ${esc(data.round)}

                    </strong>.

                </p>

            `;

        }


        // ==============================================
        // QUALIFICATION TIE
        // ==============================================

        else if (

            data?.state === "tie" &&

            data.squads?.length

        ) {

            requiredSelections = data.choose;


            html += `

                <h3>

                    Qualification tie detected

                </h3>

                <p>

                    ${esc(data.squads.length)}
                    squads have identical ranking scores.

                </p>

                <p>

                    Select exactly

                    <strong>

                        ${esc(requiredSelections)}

                    </strong>

                    squad(s) after resolving the tie.

                </p>


                <div class="checkbox-grid">

                    ${data.squads.map(squad => `

                        <label class="check">

                            <input
                                type="checkbox"
                                name="qualification-team"
                                value="${esc(squad.team_id)}"
                            >

                            ${esc(squad.team_name)}

                            (#${esc(squad.team_id)})

                        </label>

                    `).join("")}

                </div>


                <div class="form-actions">

                    <button
                        type="button"
                        class="btn primary"
                        data-check
                    >

                        Confirm qualification

                    </button>

                </div>

            `;

        }


        // ==============================================
        // WAITING OR OTHER QUALIFICATION STATES
        // ==============================================

        else {

            html += `

                <p class="muted">

                    ${esc(

                        messages[data?.state] ||

                        "Check whether squads can advance."

                    )}

                </p>

            `;


            if (

                !["completed", "cancelled"].includes(
                    data?.state
                )

            ) {

                html += `

                    <button
                        type="button"
                        class="btn secondary"
                        data-check
                    >

                        Check qualification

                    </button>

                `;

            }

        }


        // ==============================================
        // QUALIFICATION NAVIGATION
        // ==============================================

        qualificationBox.innerHTML = html + `

            <div class="form-actions">

                <a
                    class="btn secondary"
                    href="admin-rounds.html?tournament=${encodeURIComponent(tournamentSelect.value)}"
                >

                    View rounds

                </a>


                <a
                    class="btn secondary"
                    href="admin-leaderboard.html?tournament=${encodeURIComponent(tournamentSelect.value)}"
                >

                    View leaderboard

                </a>

            </div>

        `;


        qualificationBox.hidden = false;

    }


    // ==================================================
    // AUTOMATIC SCORE CALCULATION
    // ==================================================

    function calculateScore(row) {

        const field = name => {

            return row.querySelector(

                `[name="${name}"]`

            );

        };


        const attendance = field("attendance").value;

        const present = attendance === "present";


        // Disable scores for absent and disqualified squads

        for (const name of [

            "placement",

            "kills",

            "penalty"

        ]) {

            field(name).disabled = !present;


            if (!present) {

                field(name).value =

                    name === "placement" ? "" : "0";

            }

        }


        // Get entered values

        const placement = present

            ? field("placement").valueAsNumber

            : null;


        const kills = field("kills").valueAsNumber;

        const penalty = field("penalty").valueAsNumber;


        // Calculate placement points

        const placementPoints =

            currentData.scoring.placement_points[placement] ?? 0;


        // Calculate kill points

        const killPoints =

            kills * currentData.scoring.points_per_kill;


        // Calculate total points

        const totalPoints =

            placementPoints +

            killPoints -

            penalty;


        // Display calculated points

        row.querySelector(

            "[data-placement-points]"

        ).textContent = placementPoints;


        row.querySelector(

            "[data-kill-points]"

        ).textContent = Number.isFinite(killPoints)

            ? killPoints : "—";


        row.querySelector(

            "[data-total]"

        ).textContent = Number.isFinite(totalPoints)

            ? totalPoints : "—";


        // Return result data for backend

        return {

            match_team_id: Number(
                row.dataset.id
            ),

            attendance: attendance,

            placement: placement,

            kills: kills,

            penalty: penalty

        };

    }


    // ==================================================
    // RENDER MATCH RESULT EDITOR
    // ==================================================

    function renderResults() {

        const match = currentData.match;

        const squads = currentData.squads;


        const locked =

            currentData.published ||

            ["completed", "cancelled"].includes(
                match.status
            ) ||

            ["completed", "cancelled"].includes(
                match.round_status
            ) ||

            !["open", "closed", "ongoing"].includes(
                match.tournament_status
            );


        editor.classList.remove("empty");


        // Generate numeric input

        const numberInput = (

            name,

            value,

            minimum,

            maximum

        ) => `

            <input
                type="number"
                name="${name}"
                aria-label="${name}"
                value="${esc(value)}"
                min="${minimum}"
                max="${maximum}"
                step="1"
                required
                style="width:85px"
            >

        `;


        // ==============================================
        // GENERATE SQUAD ROWS
        // ==============================================

        const rows = squads.map(squad => {

            const attendance =

                squad.attendance === "expected"

                    ? "present"

                    : squad.attendance;


            return `

                <tr data-id="${esc(squad.id)}">

                    <td>

                        <strong>

                            ${esc(squad.slot)}

                        </strong>

                    </td>


                    <td>

                        <strong>

                            ${esc(squad.team_name)}

                        </strong>

                    </td>


                    <td>

                        <select
                            name="attendance"
                            aria-label="Attendance"
                        >

                            <option
                                value="present"
                                ${attendance === "present"
                                    ? "selected" : ""}
                            >

                                Present

                            </option>


                            <option
                                value="absent"
                                ${attendance === "absent"
                                    ? "selected" : ""}
                            >

                                Absent

                            </option>


                            <option
                                value="disqualified"
                                ${attendance === "disqualified"
                                    ? "selected" : ""}
                            >

                                Disqualified

                            </option>

                        </select>

                    </td>


                    <td>

                        ${numberInput(

                            "placement",

                            squad.placement ?? "",

                            1,

                            match.max_teams

                        )}

                    </td>


                    <td>

                        ${numberInput(

                            "kills",

                            squad.kills ?? 0,

                            0,

                            1000

                        )}

                    </td>


                    <td data-placement-points>

                        ${esc(squad.placement_points ?? 0)}

                    </td>


                    <td data-kill-points>

                        ${esc(squad.kill_points ?? 0)}

                    </td>


                    <td>

                        ${numberInput(

                            "penalty",

                            squad.penalty ?? 0,

                            0,

                            10000

                        )}

                    </td>


                    <td>

                        <strong data-total>

                            ${esc(squad.total ?? 0)}

                        </strong>

                    </td>

                </tr>

            `;

        }).join("");



        // ==============================================
        // DISPLAY MATCH DETAILS AND SCORES
        // ==============================================

        editor.innerHTML = `

            <div class="panel-head">

                <div>

                    <h3>

                        ${esc(match.tournament_name)}

                    </h3>

                    <p>

                        ${esc(match.round_name)}

                        · ${esc(match.group_name)}

                        · Match ${esc(match.match_number)}

                    </p>

                    <p>

                        ${esc(match.map_name)}

                        · ${esc(when(match.scheduled_at))} IST

                    </p>

                </div>


                <span class="badge">

                    ${

                        currentData.published

                        ? "Published"

                        : esc(match.status)

                    }

                </span>

            </div>


            <!-- Scoring configuration -->

            <p class="muted">

                Placement points:

                ${esc(

                    Object.values(

                        currentData.scoring.placement_points

                    ).join(", ")

                )}

                · Points per kill:

                ${esc(

                    currentData.scoring.points_per_kill

                )}

            </p>


            <!-- Score editor -->

            <div class="table-wrap">

                <table>

                    <thead>

                        <tr>

                            <th>Slot</th>

                            <th>Squad</th>

                            <th>Attendance</th>

                            <th>Placement</th>

                            <th>Kills</th>

                            <th>Placement points</th>

                            <th>Kill points</th>

                            <th>Penalty</th>

                            <th>Total points</th>

                        </tr>

                    </thead>


                    <tbody>

                        ${

                            rows ||

                            `

                                <tr>

                                    <td
                                        colspan="9"
                                        class="empty"
                                    >

                                        No squads assigned to this match.

                                    </td>

                                </tr>

                            `

                        }

                    </tbody>

                </table>

            </div>

        `;


        // ==============================================
        // LOCK PUBLISHED RESULTS
        // ==============================================

        if (locked) {

            editor.querySelectorAll(

                "input, select"

            ).forEach(element => {

                element.disabled = true;

            });

        } else {

            editor.querySelectorAll(

                "tr[data-id]"

            ).forEach(calculateScore);

        }


        actions.hidden = locked || !rows;

        publishButton.disabled = locked || !rows;


        if (currentData.published) {

            displayQualification();

        }

    }


    // ==================================================
    // LOAD SELECTED MATCH RESULTS
    // ==================================================

    async function loadResults() {

        const version = resetEditor();


        if (!matchSelect.value) {

            editor.textContent = "No matches available.";

            return;

        }


        try {

            const data = await getJSON(

                `/api/v1/matches/${encodeURIComponent(matchSelect.value)}/results`

            );


            // Ignore outdated API response

            if (version !== requestVersion) {

                return;

            }


            currentData = data;

            renderResults();


        } catch (error) {

            if (version === requestVersion) {

                editor.textContent =

                    "Unable to load match results.";

                showError(error.message);

            }

        }

    }


    // ==================================================
    // LOAD ROUNDS, GROUPS AND MATCHES
    // ==================================================

    async function loadMatches(preferredMatch = null) {

        const version = resetEditor();

        matchSelect.replaceChildren();

        matchSelect.disabled = true;


        if (!tournamentSelect.value) {

            editor.textContent = "Select a tournament.";

            return;

        }


        try {

            const data = await getJSON(

                `/api/v1/tournaments/${encodeURIComponent(tournamentSelect.value)}/rounds`

            );


            if (version !== requestVersion) {

                return;

            }


            for (const round of data.rounds) {

                for (const group of round.groups) {

                    for (const match of group.matches) {

                        const label =

                            `${round.name} · ` +

                            `${group.name} · ` +

                            `Match ${match.number} · ` +

                            `${match.map} · ` +

                            `${match.status}`;


                        matchSelect.add(

                            new Option(

                                label,

                                match.id

                            )

                        );

                    }

                }

            }


            // Select match from URL

            if (

                [...matchSelect.options].some(

                    option => option.value === preferredMatch

                )

            ) {

                matchSelect.value = preferredMatch;

            }


            matchSelect.disabled =

                !matchSelect.options.length;


            await loadResults();


        } catch (error) {

            if (version === requestVersion) {

                editor.textContent = "Unable to load matches.";

                showError(error.message);

            }

        }

    }


    // ==================================================
    // PUBLISH RESULTS OR PROCESS QUALIFICATION
    // ==================================================

    async function submitResults(retryQualification = false) {

        if (

            saving ||

            !currentData ||

            String(currentData.match.match_id) !== matchSelect.value

        ) {

            return;

        }


        $("#page-error").hidden = true;


        let body;


        // ==============================================
        // MANUAL QUALIFICATION AND TIE RESOLUTION
        // ==============================================

        if (retryQualification) {

            const selectedIds = [

                ...qualificationBox.querySelectorAll(

                    "input:checked"

                )

            ].map(input => Number(input.value));


            if (selectedIds.length !== requiredSelections) {

                showError(

                    `Select exactly ${requiredSelections} squad(s).`

                );

                return;

            }


            if (!window.confirm(

                "Process qualification now? Eligible squads may advance."

            )) {

                return;

            }


            body = {

                selected_team_ids: selectedIds

            };

        }


        // ==============================================
        // PUBLISH MATCH RESULTS
        // ==============================================

        else {

            if (

                publishButton.disabled ||

                currentData.published

            ) {

                return;

            }


            // Validate all enabled inputs

            for (const input of editor.querySelectorAll(

                "input:enabled"

            )) {

                if (!input.reportValidity()) {

                    return;

                }

            }


            // Collect all squad results

            const results = [

                ...editor.querySelectorAll(

                    "tr[data-id]"

                )

            ].map(calculateScore);


            // Get participating squad placements

            const placements = results

                .filter(

                    item => item.attendance === "present"

                )

                .map(

                    item => item.placement

                )

                .sort(

                    (a, b) => a - b

                );


            // Validate duplicate and missing placements

            if (

                !placements.length ||

                placements.some(

                    (position, index) =>

                        position !== index + 1

                )

            ) {

                showError(

                    "Present squads need unique consecutive " +

                    "placements starting from 1."

                );

                return;

            }


            // Confirm final publication

            if (!window.confirm(

                "Publish and lock these scores? " +

                "Eligible squads may automatically advance."

            )) {

                return;

            }


            body = {

                results: results

            };

        }


        // ==============================================
        // PREVENT DUPLICATE SUBMISSION
        // ==============================================

        saving = true;

        tournamentSelect.disabled = true;

        matchSelect.disabled = true;

        editor.inert = true;

        qualificationBox.inert = true;

        publishButton.disabled = true;


        publishButton.textContent =

            retryQualification

                ? "Processing qualification…"

                : "Publishing results…";


        try {

            const matchId = encodeURIComponent(

                matchSelect.value

            );


            const endpoint = retryQualification

                ? "qualify"

                : "results";


            const method = retryQualification

                ? "POST"

                : "PUT";


            const url =

                `/api/v1/matches/${matchId}/${endpoint}`;


            // Send results to FastAPI

            const result = await saveJSON(

                url,

                method,

                body

            );


            // Reload verified scores

            if (!retryQualification) {

                await loadResults();

            }


            // Display qualification status

            displayQualification(

                result.qualification

            );


        } catch (error) {

            showError(error.message);


        } finally {

            saving = false;

            tournamentSelect.disabled = false;

            matchSelect.disabled = false;

            editor.inert = false;

            qualificationBox.inert = false;


            publishButton.disabled = actions.hidden;


            publishButton.textContent =

                "Publish verified results";

        }

    }


    // ==================================================
    // LIVE POINT CALCULATION
    // ==================================================

    function handleScoreChange(event) {

        const row = event.target.closest(

            "tr[data-id]"

        );


        if (

            row &&

            currentData &&

            !currentData.published

        ) {

            calculateScore(row);

        }

    }


    editor.addEventListener(

        "input",

        handleScoreChange

    );


    editor.addEventListener(

        "change",

        handleScoreChange

    );


    // ==================================================
    // PUBLISH BUTTON
    // ==================================================

    publishButton.onclick = () => {

        submitResults(false);

    };


    // ==================================================
    // QUALIFICATION BUTTON
    // ==================================================

    qualificationBox.onclick = event => {

        if (event.target.closest("[data-check]")) {

            submitResults(true);

        }

    };


    // ==================================================
    // TOURNAMENT AND MATCH CHANGE EVENTS
    // ==================================================

    tournamentSelect.onchange = () => {

        loadMatches(null);

    };


    matchSelect.onchange = loadResults;


    // ==================================================
    // FETCH TOURNAMENT DROPDOWN
    // ==================================================

    const tournaments = await getJSON(

        "/api/v1/tournaments/management/options"

    );


    tournamentSelect.replaceChildren();


    if (!tournaments.length) {

        tournamentSelect.add(

            new Option(

                "No tournaments available",

                ""

            )

        );


        editor.textContent =

            "No tournaments available.";

        return;

    }


    for (const tournament of tournaments) {

        tournamentSelect.add(

            new Option(

                `${tournament.name} · #${tournament.id}`,

                tournament.id

            )

        );

    }


    // Select tournament from URL parameters

    const preferredTournament = params.get(

        "tournament"

    );


    if (

        tournaments.some(

            tournament =>

                String(tournament.id) === preferredTournament

        )

    ) {

        tournamentSelect.value = preferredTournament;

    }


    // Load selected tournament matches

    await loadMatches(

        params.get("match")

    );

}


// ======================================================
// ADMIN AND PLAYER LEADERBOARD
// ======================================================

async function initializeLeaderboard() {

    const tournamentSelect = $("#tournament-select");

    const roundSelect = $("#round-select");

    const tbody = $("#rankings");


    // ==================================================
    // FETCH VERIFIED RANKINGS
    // ==================================================

    const data = await getJSON(

        "/api/v1/rankings"

    );


    const tournaments = new Map();


    for (const item of data) {

        tournaments.set(

            String(item.tournament_id),

            item.tournament_name

        );

    }


    tournamentSelect.replaceChildren();


    // ==================================================
    // NO PUBLISHED RESULTS
    // ==================================================

    if (!data.length) {

        tournamentSelect.add(

            new Option(

                "No published tournaments",

                ""

            )

        );


        roundSelect.replaceChildren(

            new Option(

                "All rounds",

                ""

            )

        );


        tbody.innerHTML = `

            <tr>

                <td colspan="7" class="empty">

                    No published results available.

                </td>

            </tr>

        `;

        return;

    }


    // ==================================================
    // POPULATE TOURNAMENT OPTIONS
    // ==================================================

    for (const [id, name] of tournaments) {

        tournamentSelect.add(

            new Option(

                `${name} · #${id}`,

                id

            )

        );

    }


    // Restore selected tournament

    const preferredTournament = new URLSearchParams(

        window.location.search

    ).get("tournament");


    if (tournaments.has(preferredTournament)) {

        tournamentSelect.value = preferredTournament;

    }


    // ==================================================
    // SELECT CURRENT TOURNAMENT RESULTS
    // ==================================================

    function getSelectedResults() {

        return data.filter(

            item =>

                String(item.tournament_id) ===

                tournamentSelect.value

        );

    }


    // ==================================================
    // DISPLAY LEADERBOARD
    // ==================================================

    function renderRankings() {

        const rankings = getSelectedResults().filter(

            item =>

                String(item.round_id ?? "") ===

                roundSelect.value

        );


        if (!rankings.length) {

            tbody.innerHTML = `

                <tr>

                    <td colspan="7" class="empty">

                        No published scores.

                    </td>

                </tr>

            `;

            return;

        }


        tbody.innerHTML = rankings.map(item => `

            <tr>

                <td>

                    <strong>

                        #${esc(item.position)}

                    </strong>

                </td>


                <td>

                    <strong>

                        ${esc(item.team_name)}

                    </strong>

                </td>


                <td>

                    ${esc(item.matches)}

                </td>


                <td>

                    ${esc(item.wins)}

                </td>


                <td>

                    ${esc(item.kills)}

                </td>


                <td>

                    ${esc(item.points)}

                </td>


                <td>

                    <strong>

                        ${esc(item.total)}

                    </strong>

                </td>

            </tr>

        `).join("");

    }


    // ==================================================
    // POPULATE ROUND DROPDOWN
    // ==================================================

    function loadRoundOptions() {

        roundSelect.replaceChildren(

            new Option(

                "All rounds",

                ""

            )

        );


        const rounds = new Map();


        for (const item of getSelectedResults()) {

            if (item.round_id !== null) {

                rounds.set(

                    item.round_id,

                    `Round ${item.round_number} · ${item.round_name}`

                );

            }

        }


        for (const [id, name] of rounds) {

            roundSelect.add(

                new Option(

                    name,

                    id

                )

            );

        }


        renderRankings();

    }


    // ==================================================
    // DROPDOWN EVENTS
    // ==================================================

    tournamentSelect.onchange = loadRoundOptions;

    roundSelect.onchange = renderRankings;


    // Initialize leaderboard

    loadRoundOptions();

}


// ======================================================
// INITIALIZE ADMIN RESULTS PAGE
// ======================================================

if (

    document.body.dataset.role === "admin" &&

    document.body.dataset.page === "results"

) {

    initializeAdminResults().catch(

        error => showError(error.message)

    );

}


// ======================================================
// INITIALIZE ADMIN AND PLAYER LEADERBOARD
// ======================================================

if (

    (

        document.body.dataset.role === "admin" &&

        document.body.dataset.page === "leaderboard"

    )

    ||

    (

        document.body.dataset.role === "player" &&

        document.body.dataset.page === "rankings"

    )

) {

    initializeLeaderboard().catch(

        error => showError(error.message)

    );

}


// ======================================================
// ADMIN TEAM MANAGEMENT
// ======================================================

async function initializeAdminTeams() {

    // ==================================================
    // PAGE ELEMENTS
    // ==================================================

    const teamList = $("#team-list");

    const searchInput = $("#search");

    const teamDialog = $("#team-dialog");

    const teamDetail = $("#team-detail");

    const sessionName = $("#session-name");

    const closeButton = teamDialog.querySelector(
        "[data-close]"
    );


    // ==================================================
    // PAGE STATE
    // ==================================================

    let teams = [];

    let requestVersion = 0;


    // ==================================================
    // CLOSE TEAM DIALOG
    // ==================================================

    closeButton.onclick = () => {

        teamDialog.close();

    };


    teamDialog.addEventListener("close", () => {

        requestVersion++;

        teamDetail.replaceChildren();

    });


    // ==================================================
    // FETCH CURRENT ADMIN DETAILS
    // ==================================================

    const admin = await getJSON(
        "/api/v1/auth/me"
    );


    if (admin.role !== "admin") {

        throw new Error(
            "Administrator access required."
        );

    }


    // Display admin name

    if (sessionName) {

        sessionName.textContent =

            admin.full_name ||

            admin.name ||

            "Admin";

    }


    // ==================================================
    // FETCH REGISTERED TEAMS
    // ==================================================

    async function loadTeams() {

        teamList.innerHTML = `

            <tr>

                <td colspan="6" class="empty">

                    Loading registered teams…

                </td>

            </tr>

        `;


        const data = await getJSON(
            "/api/v1/teams"
        );


        if (!Array.isArray(data)) {

            throw new Error(
                "Invalid team information received."
            );

        }


        teams = data;

        renderTeams();

    }


    // ==================================================
    // DISPLAY TEAM STATUS
    // ==================================================

    function teamStatus(status) {

        let background;

        let color;


        if (status === "Complete") {

            background = "#dcfce7";

            color = "#166534";

        }

        else if (status === "Captain inactive") {

            background = "#fee2e2";

            color = "#b91c1c";

        }

        else {

            background = "#fef3c7";

            color = "#92400e";

        }


        return `

            <span style="

                display:inline-block;

                background:${background};

                color:${color};

                padding:5px 10px;

                border-radius:6px;

                font-size:12px;

                font-weight:600;

            ">

                ${esc(status)}

            </span>

        `;

    }


    // ==================================================
    // RENDER REGISTERED TEAMS
    // ==================================================

    function renderTeams() {

        const query = searchInput.value

            .trim()

            .toLowerCase();


        // Search squad, captain and email

        const filteredTeams = teams.filter(team => {

            return [

                team.name,

                team.captain_name,

                team.captain_email

            ].some(value =>

                String(value ?? "")

                    .toLowerCase()

                    .includes(query)

            );

        });


        // No matching teams

        if (!filteredTeams.length) {

            teamList.innerHTML = `

                <tr>

                    <td colspan="6" class="empty">

                        ${

                            teams.length

                            ? "No matching squads found."

                            : "No confirmed squads yet."

                        }

                    </td>

                </tr>

            `;

            return;

        }


        // Display team rows

        teamList.innerHTML = filteredTeams.map(

            team => `

                <tr>

                    <td>

                        <strong>

                            ${esc(team.name)}

                        </strong>

                    </td>


                    <td>

                        ${esc(team.captain_name)}

                    </td>


                    <td>

                        ${esc(team.captain_email)}

                    </td>


                    <td>

                        ${esc(team.player_count)} / 4

                    </td>


                    <td>

                        ${teamStatus(team.status)}

                    </td>


                    <td>

                        <button

                            type="button"

                            class="btn secondary"

                            data-team="${esc(team.id)}">

                            View roster

                        </button>

                    </td>

                </tr>

            `

        ).join("");

    }


    // ==================================================
    // SEARCH TEAMS IN REAL TIME
    // ==================================================

    searchInput.addEventListener(

        "input",

        renderTeams

    );


    // ==================================================
    // OPEN TEAM ROSTER
    // ==================================================

    async function openTeamRoster(teamId) {

        const currentRequest = ++requestVersion;


        teamDetail.innerHTML = `

            <div class="empty">

                Loading squad details…

            </div>

        `;


        if (!teamDialog.open) {

            teamDialog.showModal();

        }


        try {

            // Fetch selected team information

            const team = await getJSON(

                "/api/v1/teams/" +

                encodeURIComponent(teamId)

            );


            // Ignore outdated responses

            if (

                currentRequest !== requestVersion ||

                !teamDialog.open

            ) {

                return;

            }


            const players = Array.isArray(team.players)

                ? team.players

                : [];


            // ==========================================
            // GENERATE PLAYER ROWS
            // ==========================================

            const playerRows = players.map(

                player => `

                    <tr>

                        <td>

                            ${esc(player.number)}

                        </td>


                        <td>

                            <strong>

                                ${esc(player.name)}

                            </strong>

                        </td>


                        <td>

                            ${esc(player.uid)}

                        </td>


                        <td>

                            ${esc(player.email)}

                        </td>


                        <td>

                            ${

                                player.role === "captain"

                                ? "Captain"

                                : "Player"

                            }

                        </td>

                    </tr>

                `

            ).join("");


            // ==========================================
            // DISPLAY SQUAD INFORMATION
            // ==========================================

            teamDetail.innerHTML = `

                <div style="margin-bottom:24px;">

                    <h3 style="margin-bottom:12px;">

                        ${esc(team.name)}

                    </h3>


                    <p>

                        <strong>Captain</strong>

                        ${esc(team.captain_name)}

                    </p>


                    <p>

                        <strong>Email</strong>

                        ${esc(team.captain_email)}

                    </p>


                    <p>

                        <strong>Total players</strong>

                        ${esc(team.player_count)} / 4

                    </p>


                    <p>

                        <strong>Status</strong>

                        ${teamStatus(team.status)}

                    </p>

                </div>


                <h3 style="margin-bottom:16px;">

                    Squad members

                </h3>


                <div class="table-wrap">

                    <table>

                        <thead>

                            <tr>

                                <th>No.</th>

                                <th>Player name</th>

                                <th>Free Fire UID</th>

                                <th>Email</th>

                                <th>Role</th>

                            </tr>

                        </thead>


                        <tbody>

                            ${

                                playerRows ||

                                `

                                    <tr>

                                        <td

                                            colspan="5"

                                            class="empty">

                                            No players added yet.

                                        </td>

                                    </tr>

                                `

                            }

                        </tbody>

                    </table>

                </div>

            `;

        }

        catch (error) {

            if (currentRequest === requestVersion) {

                teamDetail.textContent =

                    error.message ||

                    "Unable to load squad details.";

            }

        }

    }


    // ==================================================
    // VIEW ROSTER BUTTON
    // ==================================================

    teamList.addEventListener(

        "click",

        async event => {

            const button = event.target.closest(

                "[data-team]"

            );


            if (!button) {

                return;

            }


            const teamId = button.dataset.team;


            if (!teamId) {

                return;

            }


            await openTeamRoster(teamId);

        }

    );


    // ==================================================
    // INITIAL PAGE LOAD
    // ==================================================

    await loadTeams();

}


// ======================================================
// INITIALIZE ADMIN TEAMS PAGE
// ======================================================

if (

    document.body.dataset.role === "admin" &&

    document.body.dataset.page === "teams"

) {

    initializeAdminTeams().catch(error => {

        showError(

            error.message ||

            "Unable to load registered teams."

        );


        const teamList = $("#team-list");


        if (teamList) {

            teamList.innerHTML = `

                <tr>

                    <td colspan="6" class="empty">

                        Unable to load teams.

                    </td>

                </tr>

            `;

        }

    });

}

// ======================================================
// DISPUTE STATUS BADGES
// ======================================================

function disputeBadge(status) {

    const statuses = {

        open: [
            "Pending",
            "#fef3c7",
            "#92400e"
        ],

        under_review: [
            "Under review",
            "#dbeafe",
            "#1d4ed8"
        ],

        resolved: [
            "Resolved",
            "#dcfce7",
            "#166534"
        ],

        rejected: [
            "Rejected",
            "#fee2e2",
            "#b91c1c"
        ]

    };

    const [label, background, color] =

        statuses[status] ||

        ["Unknown", "#f1f5f9", "#475569"];

    return `

        <span style="
            display:inline-block;
            background:${background};
            color:${color};
            padding:5px 10px;
            font-size:12px;
            font-weight:600;
            border-radius:6px;
        ">

            ${esc(label)}

        </span>

    `;

}


// ======================================================
// COMMON DISPUTE POST REQUEST
// ======================================================

async function disputePost(url, body, csrfToken) {

    const headers = {

        "X-CSRF-Token": csrfToken,

        "Accept": "application/json"

    };

    const multipart = body instanceof FormData;

    if (!multipart) {

        headers["Content-Type"] = "application/json";

    }

    const response = await fetch(url, {

        method: "POST",

        credentials: "same-origin",

        headers,

        body: multipart

            ? body

            : JSON.stringify(body)

    });

    const data = await response.json().catch(
        () => null
    );

    if (response.status === 401) {

        window.location.replace("/login");

        throw new Error("Please login again.");

    }

    if (!response.ok) {

        const message =

            typeof data?.detail === "string"

                ? data.detail

                : data?.detail?.[0]?.msg ||

                  "Unable to process dispute.";

        throw new Error(message);

    }

    return data;

}


// ======================================================
// PLAYER DISPUTE MANAGEMENT
// ======================================================

async function initializePlayerDisputes() {

    const tournament = $("#tournament-select");

    const match = $("#match-select");

    const form = $("#raise-form");

    const list = $("#dispute-list");

    const status = form.querySelector(".form-status");

    const submit = form.querySelector(
        '[type="submit"]'
    );

    let csrfToken = "";

    let matches = [];

    let saving = false;

    submit.disabled = true;

    match.disabled = true;


    // ==================================================
    // PLAYER DISPUTE HISTORY
    // ==================================================

    async function loadHistory() {

        const disputes = await getJSON(
            "/api/v1/me/disputes"
        );

        if (!disputes.length) {

            list.innerHTML = `

                <tr>

                    <td colspan="5" class="empty">

                        No disputes submitted yet.

                    </td>

                </tr>

            `;

            return;

        }

        list.innerHTML = disputes.map(d => `

            <tr>

                <td>

                    <strong>

                        DSP-${String(d.id).padStart(4, "0")}

                    </strong>

                </td>

                <td>

                    ${esc(d.tournament_name)}

                    <br>

                    <small>

                        ${esc(d.round_name)}
                        · Match ${esc(d.match_number)}

                    </small>

                </td>

                <td>

                    ${esc(d.subject)}

                </td>

                <td>

                    ${disputeBadge(d.status)}

                </td>

                <td style="white-space:pre-wrap;">${
                    esc(d.resolution || "Awaiting admin review")
                }</td>

            </tr>

        `).join("");

    }


    // ==================================================
    // DISPLAY ASSIGNED MATCHES
    // ==================================================

    function updateMatches() {

        match.replaceChildren(
            new Option("Select match", "")
        );

        const availableMatches = matches.filter(

            item =>

                String(item.tournament_id) ===
                tournament.value

        );

        for (const item of availableMatches) {

            const label =

                `${item.team_name} · ` +

                `${item.round_name} · ` +

                `${item.group_name} · ` +

                `Match ${item.match_number} · ` +

                `${item.map_name}`;

            match.add(

                new Option(
                    label,
                    String(item.assignment_id)
                )

            );

        }

        match.disabled = !availableMatches.length;

        submit.disabled = true;

    }


    tournament.addEventListener(
        "change",
        updateMatches
    );


    match.addEventListener("change", () => {

        submit.disabled =

            !match.value ||

            !csrfToken ||

            saving;

    });


    // ==================================================
    // SUBMIT DISPUTE
    // ==================================================

    form.addEventListener("submit", async event => {

        event.preventDefault();

        if (saving || !csrfToken) {
            return;
        }

        if (!tournament.value || !match.value) {

            status.textContent =
                "Select a tournament and match.";

            return;

        }

        const data = new FormData(form);

        const subject = String(
            data.get("subject") || ""
        ).trim();

        const description = String(
            data.get("description") || ""
        ).trim();

        const evidence = data.get("evidence");

        if (!subject || !description) {

            status.textContent =
                "Enter a subject and description.";

            return;

        }

        if (evidence instanceof File && evidence.size) {

            if (evidence.size > 5 * 1024 * 1024) {

                status.textContent =
                    "Screenshot must be smaller than 5 MB.";

                return;

            }

            if (![

                "image/png",

                "image/jpeg",

                "image/webp"

            ].includes(evidence.type)) {

                status.textContent =
                    "Choose a PNG, JPEG or WebP screenshot.";

                return;

            }

        }

        else {

            data.delete("evidence");

        }

        data.set("subject", subject);

        data.set("description", description);

        data.set("assignment_id", match.value);

        saving = true;

        submit.disabled = true;

        tournament.disabled = true;

        match.disabled = true;

        status.textContent = "Submitting dispute…";

        try {

            const result = await disputePost(

                "/api/v1/me/disputes",

                data,

                csrfToken

            );

            form.reset();

            status.textContent =

                "Dispute submitted successfully. " +

                "Reference DSP-" +

                String(result.id).padStart(4, "0");

            try {

                await loadHistory();

            }

            catch {

                status.textContent +=

                    " Refresh to see the updated history.";

            }

        }

        catch (error) {

            status.textContent = error.message;

        }

        finally {

            saving = false;

            tournament.disabled = !matches.length;

            match.disabled = !tournament.value;

            submit.disabled = !match.value;

        }

    });


    // ==================================================
    // LOAD PLAYER SESSION
    // ==================================================

    const me = await getJSON("/api/v1/auth/me");

    if (me.role !== "player" || !me.csrf_token) {

        throw new Error("Player login required.");

    }

    csrfToken = me.csrf_token;

    $("#session-name").textContent = me.full_name;


    // ==================================================
    // LOAD ELIGIBLE TOURNAMENTS
    // ==================================================

    matches = await getJSON(
        "/api/v1/me/disputes/matches"
    );

    tournament.replaceChildren(

        new Option("Select tournament", "")

    );

    const tournaments = new Map();

    for (const item of matches) {

        tournaments.set(

            item.tournament_id,

            item.tournament_name

        );

    }

    for (const [id, name] of tournaments) {

        tournament.add(

            new Option(name, String(id))

        );

    }

    if (!matches.length) {

        tournament.disabled = true;

        status.textContent =

            "No assigned matches available.";

    }

    await loadHistory();

}


// ======================================================
// ADMIN DISPUTE MANAGEMENT
// ======================================================

async function initializeAdminDisputes() {

    const list = $("#dispute-list");

    const detail = $("#dispute-detail");

    const actions = $("#dispute-actions");

    const evidenceButton = $("#dispute-ai");

    const evidenceBox = $("#dispute-evidence");

    const form = $("#resolve-form");

    const decision = $("#dispute-decision");

    const resolution = form.elements.namedItem(
        "resolution"
    );

    const submit = form.querySelector(
        '[type="submit"]'
    );

    const status = form.querySelector(
        ".form-status"
    );

    let selected = null;

    let requestVersion = 0;

    let saving = false;

    let csrfToken = "";

    actions.hidden = true;

    submit.disabled = true;


    // ==================================================
    // LOAD DISPUTE QUEUE
    // ==================================================

    async function loadDisputes() {

        const disputes = await getJSON(
            "/api/v1/disputes"
        );

        if (!disputes.length) {

            list.innerHTML = `

                <tr>

                    <td colspan="6" class="empty">

                        No disputes submitted.

                    </td>

                </tr>

            `;

            return;

        }

        list.innerHTML = disputes.map(d => `

            <tr>

                <td>

                    <strong>

                        DSP-${String(d.id).padStart(4, "0")}

                    </strong>

                </td>

                <td>

                    ${esc(d.tournament_name)}

                </td>

                <td>

                    ${esc(d.team_name)}

                </td>

                <td>

                    ${esc(d.subject)}

                </td>

                <td>

                    ${disputeBadge(d.status)}

                </td>

                <td>

                    <button

                        type="button"

                        class="btn secondary"

                        data-dispute="${esc(d.id)}">

                        Review

                    </button>

                </td>

            </tr>

        `).join("");

    }


    // ==================================================
    // OPEN INDIVIDUAL DISPUTE
    // ==================================================

    async function openDispute(id) {

        const version = ++requestVersion;

        selected = null;

        actions.hidden = true;

        detail.textContent = "Loading dispute…";

        evidenceBox.replaceChildren();

        form.reset();

        status.textContent = "";

        try {

            const d = await getJSON(

                "/api/v1/disputes/" +

                encodeURIComponent(id)

            );

            if (version !== requestVersion) {

                return;

            }

            selected = d;

            detail.classList.remove("empty");

            detail.innerHTML = `

                <h3>${esc(d.subject)}</h3>

                <p>

                    <strong>Reference</strong>

                    DSP-${String(d.id).padStart(4, "0")}

                </p>

                <p>

                    <strong>Tournament</strong>

                    ${esc(d.tournament_name)}

                </p>

                <p>

                    <strong>Squad</strong>

                    ${esc(d.team_name)}

                </p>

                <p>

                    <strong>Match</strong>

                    ${esc(d.round_name)} ·

                    ${esc(d.group_name)} ·

                    Match ${esc(d.match_number)}

                </p>

                <p>

                    <strong>Map</strong>

                    ${esc(d.map_name)}

                </p>

                <p>

                    <strong>Submitted</strong>

                    ${esc(when(d.created_at))}

                </p>

                <p>

                    <strong>Status</strong>

                    ${disputeBadge(d.status)}

                </p>

                <h3>Description</h3>

                <p style="white-space:pre-wrap;overflow-wrap:anywhere;">${
                    esc(d.description)
                }</p>

                ${d.has_image ? `

                    <h3>Supporting screenshot</h3>

                    <a href="/api/v1/disputes/${encodeURIComponent(d.id)}/evidence"
                       target="_blank"
                       rel="noopener noreferrer">

                        <img

                            src="/api/v1/disputes/${encodeURIComponent(d.id)}/evidence"

                            alt="Dispute evidence"

                            style="
                                display:block;
                                width:100%;
                                max-width:650px;
                                margin:16px 0;
                                border-radius:8px;
                                border:1px solid #e2e8f0;
                            ">

                        Open full screenshot

                    </a>

                ` : `

                    <p class="muted">

                        No screenshot submitted.

                    </p>

                `}

                ${d.resolution ? `

                    <h3>Admin response</h3>

                    <p style="white-space:pre-wrap;">${
                        esc(d.resolution)
                    }</p>

                ` : ""}

            `;

            actions.hidden = false;

            const closed = [

                "resolved",

                "rejected"

            ].includes(d.status);

            form.hidden = closed;

            form.style.display = closed ? "none" : "";

            decision.querySelector(
                '[value="under_review"]'
            ).disabled = d.status === "under_review";

            resolution.required = true;

            submit.disabled = closed;

            submit.textContent = "Save decision";

            evidenceButton.textContent =
                "View match evidence";

            detail.scrollIntoView({

                behavior: "smooth",

                block: "start"

            });

        }

        catch (error) {

            if (version === requestVersion) {

                detail.textContent = error.message;

            }

        }

    }


    // ==================================================
    // REVIEW BUTTON
    // ==================================================

    list.addEventListener("click", event => {

        const button = event.target.closest(
            "[data-dispute]"
        );

        if (!button || saving) {

            return;

        }

        openDispute(button.dataset.dispute);

    });


    // ==================================================
    // RETRIEVE DATABASE MATCH EVIDENCE
    // ==================================================

    evidenceButton.addEventListener("click", () => {

        if (!selected) {

            return;

        }

        const d = selected;

        evidenceBox.innerHTML = `

            <div style="
                margin:18px 0;
                padding:18px;
                background:#f8fafc;
                border:1px solid #e2e8f0;
                border-radius:8px;
            ">

                <h3>Recorded match evidence</h3>

                <p>

                    <strong>Lobby slot</strong>

                    ${esc(d.lobby_slot)}

                </p>

                <p>

                    <strong>Attendance</strong>

                    ${esc(d.attendance_status)}

                </p>

                ${d.total_points !== null ? `

                    <p>

                        <strong>Placement</strong>

                        ${esc(d.placement)}

                    </p>

                    <p>

                        <strong>Total kills</strong>

                        ${esc(d.total_kills)}

                    </p>

                    <p>

                        <strong>Total points</strong>

                        ${esc(d.total_points)}

                    </p>

                ` : `

                    <p>

                        Verified match results are not available yet.

                    </p>

                `}

            </div>

        `;

    });


    // ==================================================
    // DECISION CHANGE
    // ==================================================

    decision.addEventListener("change", () => {

        resolution.required =

            decision.value !== "under_review";

        const labels = {

            under_review: "Mark under review",

            resolved: "Resolve dispute",

            rejected: "Reject dispute"

        };

        submit.textContent =

            labels[decision.value] ||

            "Save decision";

    });


    // ==================================================
    // SAVE ADMIN DECISION
    // ==================================================

    form.addEventListener("submit", async event => {

        event.preventDefault();

        if (!selected || saving || !csrfToken) {

            return;

        }

        const id = selected.id;

        const selectedDecision = decision.value;

        const message = resolution.value.trim();

        if (!selectedDecision) {

            status.textContent = "Select a decision.";

            return;

        }

        if (

            selectedDecision !== "under_review" &&

            !message

        ) {

            status.textContent =
                "Enter your resolution or reason.";

            return;

        }

        saving = true;

        submit.disabled = true;

        decision.disabled = true;

        resolution.disabled = true;

        status.textContent = "Saving decision…";

        try {

            await disputePost(

                `/api/v1/disputes/${encodeURIComponent(id)}/resolve`,

                {

                    status: selectedDecision,

                    resolution: message

                },

                csrfToken

            );

            status.textContent = "Decision saved.";

            await openDispute(id);

            try {

                await loadDisputes();

            }

            catch {

                showError(
                    "Decision saved. Refresh to update the queue."
                );

            }

        }

        catch (error) {

            status.textContent = error.message;

        }

        finally {

            saving = false;

            decision.disabled = false;

            resolution.disabled = false;

            submit.disabled = form.hidden;

        }

    });


    // ==================================================
    // INITIALIZE ADMIN SESSION
    // ==================================================

    const me = await getJSON(
        "/api/v1/auth/me"
    );

    if (me.role !== "admin" || !me.csrf_token) {

        throw new Error(
            "Administrator login required."
        );

    }

    csrfToken = me.csrf_token;

    $("#session-name").textContent = me.full_name;

    await loadDisputes();

}


// ======================================================
// INITIALIZE PLAYER DISPUTES PAGE
// ======================================================

if (

    document.body.dataset.role === "player" &&

    document.body.dataset.page === "raise"

) {

    initializePlayerDisputes().catch(error => {

        showError(error.message);

        $("#dispute-list").innerHTML = `

            <tr>

                <td colspan="5" class="empty">

                    Unable to load disputes.

                </td>

            </tr>

        `;

    });

}


// ======================================================
// INITIALIZE ADMIN DISPUTES PAGE
// ======================================================

if (

    document.body.dataset.role === "admin" &&

    document.body.dataset.page === "disputes"

) {

    initializeAdminDisputes().catch(error => {

        showError(error.message);

        $("#dispute-list").innerHTML = `

            <tr>

                <td colspan="6" class="empty">

                    Unable to load disputes.

                </td>

            </tr>

        `;

    });

}

// ======================================================
// ADMIN TOURNAMENT DELETE AND CANCEL MANAGEMENT
// ======================================================

async function initializeTournamentManagementActions() {

    // ==================================================
    // PAGE ELEMENTS
    // ==================================================

    const table = document.querySelector(
        "#tournament-list"
    );

    if (!table) {

        return;

    }

    const panel = table.closest(".panel");

    if (!panel) {

        return;

    }

    // Prevent duplicate initialization

    if (document.querySelector("#tournament-management")) {

        return;

    }


    // ==================================================
    // MANAGEMENT PANEL
    // ==================================================

    const management = document.createElement("section");

    management.className = "panel";

    management.id = "tournament-management";

    management.innerHTML = `

        <div class="panel-head">

            <div>

                <h2>Manage tournament</h2>

                <p class="muted">

                    Select a tournament to cancel or
                    permanently delete it.

                </p>

            </div>

        </div>


        <div class="filterbar">

            <label>

                Tournament

                <select id="manage-tournament-select">

                    <option value="">

                        Select tournament

                    </option>

                </select>

            </label>

        </div>


        <div id="manage-tournament-info"
             class="muted">

        </div>


        <div class="form-actions">

            <button

                type="button"

                class="btn secondary"

                id="cancel-tournament-button"

                style="
                    color:#b45309;
                    border-color:#f59e0b;
                "

                disabled>

                Cancel tournament

            </button>


            <button

                type="button"

                class="btn secondary"

                id="delete-tournament-button"

                style="
                    color:#b91c1c;
                    border-color:#ef4444;
                "

                disabled>

                Delete tournament

            </button>


            <span id="tournament-action-status"

                  class="form-status"

                  role="status"

                  aria-live="polite">

            </span>

        </div>

    `;

    panel.before(management);


    // ==================================================
    // ELEMENT REFERENCES
    // ==================================================

    const select = management.querySelector(
        "#manage-tournament-select"
    );

    const deleteButton = management.querySelector(
        "#delete-tournament-button"
    );

    const cancelButton = management.querySelector(
        "#cancel-tournament-button"
    );

    const info = management.querySelector(
        "#manage-tournament-info"
    );

    const status = management.querySelector(
        "#tournament-action-status"
    );


    // ==================================================
    // STATE
    // ==================================================

    let tournaments = [];

    let csrfToken = "";

    let processing = false;


    // ==================================================
    // DISPLAY MESSAGE
    // ==================================================

    function displayMessage(message, error = false) {

        status.textContent = message;

        status.style.color = error

            ? "#b91c1c"

            : "#0f766e";

    }


    // ==================================================
    // GET SELECTED TOURNAMENT
    // ==================================================

    function selectedTournament() {

        return tournaments.find(

            tournament =>

                String(tournament.id) === select.value

        );

    }


    // ==================================================
    // UPDATE BUTTON AVAILABILITY
    // ==================================================

    function updateButtons() {
        const tournament = selectedTournament();
        const ready = Boolean(tournament && csrfToken && !processing);

        deleteButton.disabled = !ready || tournament.can_delete !== true;
        cancelButton.disabled = !ready || tournament.can_cancel !== true;

        info.textContent = "";
        if (!ready) return;

        if (tournament.can_delete === true) {
            info.textContent = tournament.status === "cancelled"
                ? "Permanent deletion also erases bookings, results, disputes, evidence and linked history."
                : "This tournament is eligible for permanent deletion.";
            info.style.color = tournament.status === "cancelled" ? "#b91c1c" : "#0f766e";
        } else {
            info.textContent = tournament.delete_reason ||
                "This tournament is protected from deletion.";
            info.style.color = "#92400e";
        }
    }


    // ==================================================
    // LOAD TOURNAMENT ACTIONS
    // ==================================================

    async function loadTournamentActions() {

        const data = await getJSON(

            "/api/v1/tournaments/management/actions"

        );


        if (!Array.isArray(data)) {

            throw new Error(

                "Invalid tournament management response."

            );

        }


        tournaments = data;

        select.replaceChildren(

            new Option("Select tournament", "")

        );


        for (const tournament of tournaments) {

            const label =

                `#${tournament.id} · ` +

                `${tournament.name} · ` +

                `${String(tournament.status).toUpperCase()}`;


            select.add(

                new Option(

                    label,

                    String(tournament.id)

                )

            );

        }


        if (!tournaments.length) {

            select.replaceChildren(

                new Option(

                    "No tournaments available",

                    ""

                )

            );

            select.disabled = true;

        }

        else {

            select.disabled = false;

        }


        updateButtons();

    }


    // ==================================================
    // TOURNAMENT SELECTION
    // ==================================================

    select.addEventListener("change", () => {

        displayMessage("");

        updateButtons();

    });


    // ==================================================
    // SEND DELETE OR CANCEL REQUEST
    // ==================================================

    async function performAction(action) {

        if (processing || !csrfToken) {

            return;

        }


        const tournament = selectedTournament();

        if (!tournament) {

            displayMessage(

                "Select a tournament first.",

                true

            );

            return;

        }


        const deleting = action === "delete";


        // Check eligibility

        if (deleting && !tournament.can_delete) {

            displayMessage(

                "This tournament cannot be deleted.",

                true

            );

            return;

        }


        if (!deleting && !tournament.can_cancel) {

            displayMessage(

                "This tournament cannot be cancelled.",

                true

            );

            return;

        }


        // ==============================================
        // CONFIRMATION POPUP
        // ==============================================

        if (deleting) {
            const expected = String(tournament.id);
            const answer = window.prompt(
                `Permanently delete "${tournament.name}" (#${expected})?\n\n` +
                "This erases all associated bookings, assignments, results, disputes, " +
                "screenshots, room credentials, notifications, audit records, rules, " +
                "rounds, matches and slots. Player accounts and squads remain.\n\n" +
                `This cannot be undone. Type ${expected} to confirm.`
            );
            if (answer === null) return;
            if (answer.trim() !== expected) {
                displayMessage("The ID did not match. Nothing was deleted.", true);
                return;
            }
        } else if (!window.confirm(
            `Cancel "${tournament.name}" (#${tournament.id})?\n\n` +
            "Confirmed bookings and unfinished matches will be cancelled. " +
            "History will remain until you choose Delete."
        )) {
            return;
        }

        // ==============================================
        // PREVENT DUPLICATE REQUESTS
        // ==============================================

        processing = true;

        select.disabled = true;

        deleteButton.disabled = true;

        cancelButton.disabled = true;


        displayMessage(

            deleting

                ? "Deleting tournament…"

                : "Cancelling tournament…"

        );


        try {

            const tournamentId = encodeURIComponent(

                tournament.id

            );


            const url = deleting

                ? `/api/v1/tournaments/${tournamentId}`

                : `/api/v1/tournaments/${tournamentId}/cancel`;


            const response = await fetch(

                url,

                {

                    method: deleting

                        ? "DELETE"

                        : "POST",

                    credentials: "same-origin",

                    headers: {

                        "Accept": "application/json",

                        "X-CSRF-Token": csrfToken

                    }

                }

            );


            const result = await response.json()

                .catch(() => null);


            // Session expired

            if (response.status === 401) {

                window.location.replace("/login");

                return;

            }


            // Backend errors

            if (!response.ok) {

                throw new Error(

                    typeof result?.detail === "string"

                        ? result.detail

                        : "Unable to update tournament."

                );

            }


            // Validate success response

            if (!result?.success) {

                throw new Error(

                    "Unexpected response. Refresh before retrying."

                );

            }


            // ==========================================
            // SUCCESS
            // ==========================================

            if (deleting) {

                displayMessage(

                    "Tournament deleted successfully."

                );

            }

            else {

                displayMessage(

                    `Tournament cancelled. ` +

                    `${result.cancelled_bookings} bookings and ` +

                    `${result.cancelled_matches} matches cancelled.`

                );

            }


            // Refresh tournament list

            window.setTimeout(() => {

                window.location.reload();

            }, 1500);


        }

        catch (error) {

            displayMessage(

                error.message ||

                "Tournament operation failed.",

                true

            );

            processing = false;

            select.disabled = false;

            updateButtons();

        }

    }


    // ==================================================
    // DELETE BUTTON
    // ==================================================

    deleteButton.addEventListener(

        "click",

        () => performAction("delete")

    );


    // ==================================================
    // CANCEL BUTTON
    // ==================================================

    cancelButton.addEventListener(

        "click",

        () => performAction("cancel")

    );


    // ==================================================
    // VERIFY ADMIN SESSION
    // ==================================================

    const admin = await getJSON(
        "/api/v1/auth/me"
    );


    if (

        admin.role !== "admin" ||

        !admin.csrf_token

    ) {

        throw new Error(

            "Administrator login required."

        );

    }


    csrfToken = admin.csrf_token;


    // Load management options

    await loadTournamentActions();

}


// ======================================================
// INITIALIZE TOURNAMENT MANAGEMENT
// ======================================================

if (

    document.body.dataset.role === "admin" &&

    document.body.dataset.page === "scrims"

) {

    initializeTournamentManagementActions()

        .catch(error => {

            showError(

                error.message ||

                "Unable to load tournament management."

            );

        });

}

// ======================================================
// ADMIN ANALYTICS DASHBOARD
// ======================================================

async function initializeAnalytics() {

    // ==================================================
    // PAGE ELEMENTS
    // ==================================================

    const form = $("#analytics-form");

    const status = form.querySelector(".form-status");

    const button = form.querySelector(
        'button[type="submit"]'
    );

    const from = form.elements.namedItem("from");

    const to = form.elements.namedItem("to");

    const list = $("#analytics-list");

    const stats = $("#total_tournaments").closest(".stats");

    const charts = [];


    // ==================================================
    // ALLOW OPTIONAL DATE FILTERS
    // ==================================================

    from.required = false;

    to.required = false;


    // ==================================================
    // ALL TIME BUTTON
    // ==================================================

    button.insertAdjacentHTML(

        "afterend",

        `

        <button
            class="btn secondary"
            type="button"
            id="all-time">

            All time

        </button>

        `

    );


    // ==================================================
    // ADDITIONAL ANALYTICS PANELS
    // ==================================================

    stats.insertAdjacentHTML(

        "afterend",

        `

        <div class="stats"
             id="extra-stats">
        </div>


        <div id="analytics-charts"
             style="
                display:grid;
                gap:16px;
                grid-template-columns:
                    repeat(auto-fit,minmax(min(100%,290px),1fr));
             ">
        </div>


        <section class="panel">

            <div class="panel-head">

                <div>

                    <h2>Top performing squads</h2>

                    <p class="muted">

                        Top 10 squads based on verified match points.

                    </p>

                </div>

            </div>


            <div class="table-wrap">

                <table>

                    <thead>

                        <tr>

                            <th>Rank</th>

                            <th>Squad</th>

                            <th>Total kills</th>

                            <th>Total points</th>

                        </tr>

                    </thead>


                    <tbody id="analytics-leaders">

                        <tr>

                            <td colspan="4" class="empty">

                                Loading rankings…

                            </td>

                        </tr>

                    </tbody>

                </table>

            </div>

        </section>

        `

    );


    // ==================================================
    // CREATE CHART
    // ==================================================

    function createChart(title, entries) {

        const panel = document.createElement("section");

        panel.className = "panel";

        panel.style.minWidth = "0";


        panel.innerHTML = `

            <div class="panel-head">

                <div>

                    <h2>${esc(title)}</h2>

                </div>

            </div>

        `;


        $("#analytics-charts").append(panel);


        // Empty chart

        if (

            !entries.length ||

            !entries.some(([, value]) => value)

        ) {

            panel.insertAdjacentHTML(

                "beforeend",

                `

                <p class="muted">

                    No records available yet.

                </p>

                `

            );

            return;

        }


        // Accessible chart description

        const summary = entries.map(

            ([label, value]) =>

                `${label} (${value})`

        ).join(", ");


        // Text fallback if Chart.js fails to load

        if (!window.Chart) {

            const message = document.createElement("p");

            message.textContent = summary;

            panel.append(message);

            return;

        }


        // Chart container

        const box = document.createElement("div");

        box.style.position = "relative";

        box.style.height = "245px";


        const canvas = document.createElement("canvas");

        canvas.setAttribute("role", "img");

        canvas.setAttribute("aria-label", summary);

        panel.append(box);

        box.append(canvas);


        // Generate chart

        const chart = new window.Chart(canvas, {

            type: "bar",

            data: {

                labels: entries.map(
                    ([label]) => label
                ),

                datasets: [

                    {

                        label: title,

                        data: entries.map(
                            ([, value]) => value
                        ),

                        backgroundColor: "#299989",

                        hoverBackgroundColor: "#176b62",

                        borderRadius: 5,

                        maxBarThickness: 50

                    }

                ]

            },

            options: {

                responsive: true,

                maintainAspectRatio: false,

                plugins: {

                    legend: {

                        display: false

                    },

                    tooltip: {

                        enabled: true

                    }

                },

                scales: {

                    x: {

                        grid: {

                            display: false

                        }

                    },

                    y: {

                        beginAtZero: true,

                        ticks: {

                            precision: 0

                        }

                    }

                }

            }

        });


        charts.push(chart);

    }


    // ==================================================
    // RENDER DASHBOARD DATA
    // ==================================================

    function renderAnalytics(data) {

        const metrics = data.metrics;


        // ==============================================
        // EXISTING KPI CARDS
        // ==============================================

        $("#total_tournaments").textContent =

            metrics.total_tournaments;


        $("#confirmed_bookings").textContent =

            metrics.confirmed_bookings;


        $("#occupancy_percent").textContent =

            metrics.occupancy_percent + "%";


        $("#completed_matches").textContent =

            metrics.completed_matches;


        // ==============================================
        // ADDITIONAL KPI CARDS
        // ==============================================

        const openDisputes =

            (data.disputes.open || 0) +

            (data.disputes.under_review || 0);


        const extraMetrics = [

            [
                "Registered squads",
                data.teams
            ],

            [
                "Roster players",
                data.players
            ],

            [
                "Tournament completion",
                metrics.completion_percent + "%"
            ],

            [
                "Open disputes",
                openDisputes
            ]

        ];


        $("#extra-stats").innerHTML = extraMetrics.map(

            ([label, value]) => `

                <section class="stat">

                    <span>

                        ${esc(label)}

                    </span>

                    <strong>

                        ${esc(value)}

                    </strong>

                </section>

            `

        ).join("");


        // ==============================================
        // TOURNAMENT PERFORMANCE TABLE
        // ==============================================

        if (!data.tournaments.length) {

            list.innerHTML = `

                <tr>

                    <td colspan="6" class="empty">

                        No tournaments in this reporting period.

                    </td>

                </tr>

            `;

        }

        else {

            list.innerHTML = data.tournaments.map(

                tournament => `

                    <tr>

                        <td>

                            <strong>

                                ${esc(tournament.name)}

                            </strong>

                            <br>

                            <small class="muted">

                                ${esc(when(tournament.start_at))}

                            </small>

                        </td>

                        <td>

                            ${esc(tournament.capacity)}

                        </td>

                        <td>

                            ${esc(tournament.bookings)}

                        </td>

                        <td>

                            ${esc(tournament.occupancy)}%

                        </td>

                        <td>

                            ${esc(tournament.completed_matches)}

                        </td>

                        <td>

                            ${esc(tournament.disputes)}

                        </td>

                    </tr>

                `

            ).join("");

        }


        // ==============================================
        // TOP PERFORMING SQUADS
        // ==============================================

        const leaders = $("#analytics-leaders");


        if (!data.leaders.length) {

            leaders.innerHTML = `

                <tr>

                    <td colspan="4" class="empty">

                        No verified match results yet.

                    </td>

                </tr>

            `;

        }

        else {

            leaders.innerHTML = data.leaders.map(

                (team, index) => `

                    <tr>

                        <td>

                            <strong>

                                #${index + 1}

                            </strong>

                        </td>

                        <td>

                            ${esc(team.team_name)}

                        </td>

                        <td>

                            ${esc(team.kills)}

                        </td>

                        <td>

                            <strong>

                                ${esc(team.points)}

                            </strong>

                        </td>

                    </tr>

                `

            ).join("");

        }


        // ==============================================
        // DESTROY PREVIOUS CHARTS
        // ==============================================

        charts.splice(0).forEach(chart => {

            chart.destroy();

        });


        $("#analytics-charts").replaceChildren();


        // ==============================================
        // BOOKING TREND CHART
        // ==============================================

        const bookingTrend = Object.entries(

            data.trend

        ).sort(

            ([firstDate], [secondDate]) =>

                firstDate.localeCompare(secondDate)

        );


        createChart(

            "Confirmed bookings by booking date",

            bookingTrend

        );


        // ==============================================
        // MOST PLAYED MAPS CHART
        // ==============================================

        const maps = Object.entries(

            data.maps

        ).sort(

            (a, b) => b[1] - a[1]

        );


        createChart(

            "Completed matches by map",

            maps

        );


        // ==============================================
        // DISPUTE STATUS CHART
        // ==============================================

        const disputeStats = [

            [
                "Pending",
                data.disputes.open || 0
            ],

            [
                "Under review",
                data.disputes.under_review || 0
            ],

            [
                "Resolved",
                data.disputes.resolved || 0
            ],

            [
                "Rejected",
                data.disputes.rejected || 0
            ]

        ];


        createChart(

            "Disputes by status",

            disputeStats

        );

    }


    // ==================================================
    // LOAD ANALYTICS FROM FASTAPI
    // ==================================================

    async function loadAnalytics() {

        if (button.disabled) {

            return;

        }


        // Validate dates

        if (

            from.value &&

            to.value &&

            from.value > to.value

        ) {

            status.textContent =

                "From date cannot be after To date.";

            return;

        }


        // Prepare API query parameters

        const query = new URLSearchParams();


        if (from.value) {

            query.set("from", from.value);

        }


        if (to.value) {

            query.set("to", to.value);

        }


        // Disable controls while loading

        const controls = [

            from,

            to,

            button,

            $("#all-time")

        ];


        controls.forEach(control => {

            control.disabled = true;

        });


        $("#page-error").hidden = true;

        status.textContent = "Loading analytics…";


        try {

            const data = await getJSON(

                "/api/v1/admin/analytics?" +

                query.toString()

            );


            renderAnalytics(data);


            status.textContent =

                "Tournament start dates in IST. "

                + "Draft and cancelled tournaments excluded.";

        }

        catch (error) {

            showError(

                error.message ||

                "Unable to load analytics."

            );


            status.textContent =

                "Unable to refresh report.";


            if (!$("#extra-stats").children.length) {

                list.innerHTML = `

                    <tr>

                        <td colspan="6" class="empty">

                            Unable to load tournament data.

                        </td>

                    </tr>

                `;


                $("#analytics-leaders").innerHTML = `

                    <tr>

                        <td colspan="4" class="empty">

                            Unable to load rankings.

                        </td>

                    </tr>

                `;

            }

        }

        finally {

            controls.forEach(control => {

                control.disabled = false;

            });

        }

    }


    // ==================================================
    // APPLY DATE RANGE
    // ==================================================

    form.addEventListener("submit", async event => {

        event.preventDefault();

        await loadAnalytics();

    });


    // ==================================================
    // RESET DATE RANGE
    // ==================================================

    $("#all-time").addEventListener("click", async () => {

        from.value = "";

        to.value = "";

        await loadAnalytics();

    });


    // ==================================================
    // VERIFY ADMIN SESSION
    // ==================================================

    const admin = await getJSON(

        "/api/v1/auth/me"

    );


    if (admin.role !== "admin") {

        throw new Error(

            "Administrator access required."

        );

    }


    $("#session-name").textContent =

        admin.full_name || "Admin";


    // ==================================================
    // INITIAL LOAD
    // ==================================================

    await loadAnalytics();

}


// ======================================================
// INITIALIZE ADMIN ANALYTICS PAGE
// ======================================================

if (

    document.body.dataset.role === "admin" &&

    document.body.dataset.page === "analytics"

) {

    initializeAnalytics().catch(error => {

        showError(

            error.message ||

            "Unable to initialize analytics."

        );

    });

}
// ======================================================
// ADMIN AI ASSISTANT
// ======================================================

async function initializeArenaAssistant() {

    const form = document.querySelector(
        "#assistant-form"
    );

    const input = document.querySelector(
        "#assistant-question"
    );

    const chat = document.querySelector(
        "#assistant-chat"
    );

    const tournamentSelect = document.querySelector(
        "#assistant-tournament"
    );

    const sendButton = document.querySelector(
        "#send-question"
    );

    const clearButton = document.querySelector(
        "#clear-chat"
    );

    if (!form || !input || !chat ||
    !tournamentSelect || !sendButton || !clearButton) {

    throw new Error(
        "AI assistant HTML elements are missing. " +
        "Please check admin-assistant.html."
    );

}

const status = form.querySelector(
    ".form-status"
);

if (!status) {

    throw new Error(
        "Assistant form status element is missing."
    );

}

    const errorBox = document.querySelector(
        "#page-error"
    );

    const suggestions = document.querySelectorAll(
        "[data-question]"
    );

    let csrfToken = "";

    let busy = false;


    // ==================================================
    // DISPLAY ERROR
    // ==================================================

    function displayError(message) {

        errorBox.textContent = message;

        errorBox.hidden = false;

    }


    function clearError() {

        errorBox.textContent = "";

        errorBox.hidden = true;

    }


    // ==================================================
    // REQUEST HELPER
    // ==================================================

    async function assistantRequest(
        url,
        options = {}
    ) {

        const response = await fetch(url, {

            credentials: "same-origin",

            cache: "no-store",

            ...options

        });

        if (response.status === 401) {

            window.location.replace("/login");

            throw new Error(
                "Please sign in again."
            );

        }

        const data = await response.json().catch(
            () => null
        );

        if (!response.ok) {

            let message = "Unable to process the request.";

            if (typeof data?.detail === "string") {

                message = data.detail;

            } else if (Array.isArray(data?.detail)) {

                message = data.detail
                    .map(item => item.msg)
                    .join(", ");

            }

            if (response.status === 429) {

                message =
                    "Too many questions. Please wait a minute.";

            }

            throw new Error(message);

        }

        if (data === null) {

            throw new Error(
                "The server returned an invalid response."
            );

        }

        return data;

    }


    // ==================================================
    // ENABLE OR DISABLE CONTROLS
    // ==================================================

    function setBusy(value) {

        busy = value;

        sendButton.disabled = value;

        tournamentSelect.disabled = value;

        clearButton.disabled = value;

        input.disabled = value;

        suggestions.forEach(button => {

            button.disabled = value;

        });

        sendButton.textContent = value
            ? "Thinking…"
            : "Ask AI";

        status.textContent = value
            ? "Retrieving tournament information…"
            : "";

    }


    // ==================================================
    // SCROLL CHAT
    // ==================================================

    function scrollChat() {

        chat.scrollTop = chat.scrollHeight;

    }


    // ==================================================
    // CREATE CHAT MESSAGE
    // ==================================================

    function addMessage(
        sender,
        message,
        type
    ) {

        const container = document.createElement("div");

        container.className =
            "assistant-message " + type;

        const title = document.createElement(
            "strong"
        );

        title.textContent = sender;

        const paragraph = document.createElement(
            "p"
        );

        paragraph.textContent = message;

        container.append(
            title,
            paragraph
        );

        chat.append(container);

        scrollChat();

        return container;

    }


    // ==================================================
    // TABLE COLUMN NAMES
    // ==================================================

    const columnNames = {

        id: "Tournament ID",

        name: "Tournament",

        booked: "Booked",

        max_teams: "Capacity",

        percent: "Occupancy",

        team_id: "Team ID",

        team_name: "Squad",

        verified_kills: "Verified kills",

        round_number: "Round",

        round_name: "Round name",

        group_name: "Group",

        match_number: "Match",

        map_name: "Map",

        start_ist: "Start (IST)",

        rules: "Rules",

        confirmed_bookings_today: "Bookings today",

        unresolved_disputes: "Unresolved disputes"

    };


    // ==================================================
    // CREATE DATABASE RESULT TABLE
    // ==================================================

    function createResultTable(
        container,
        rows
    ) {

        if (!Array.isArray(rows) || !rows.length) {

            return;

        }

        const columns = Object.keys(rows[0]);

        const wrapper = document.createElement(
            "div"
        );

        wrapper.className = "table-wrap";

        const table = document.createElement(
            "table"
        );

        const thead = document.createElement(
            "thead"
        );

        const headerRow = document.createElement(
            "tr"
        );


        // Table headings

        for (const column of columns) {

            const th = document.createElement(
                "th"
            );

            th.scope = "col";

            th.textContent =
                columnNames[column] || column;

            headerRow.append(th);

        }

        thead.append(headerRow);

        table.append(thead);


        // Table body

        const tbody = document.createElement(
            "tbody"
        );

        for (const row of rows) {

            const tr = document.createElement(
                "tr"
            );

            for (const column of columns) {

                const td = document.createElement(
                    "td"
                );

                let value = row[column];

                if (value === null || value === undefined) {

                    value = "—";

                } else if (column === "percent") {

                    value = Number(value).toFixed(2) + "%";

                } else if (column === "match_number") {

                    value = "Match " + value;

                }

                td.textContent = String(value);

                tr.append(td);

            }

            tbody.append(tr);

        }

        table.append(tbody);

        wrapper.append(table);

        container.append(wrapper);

        scrollChat();

    }


    // ==================================================
    // LOAD TOURNAMENT LIST
    // ==================================================

    async function loadTournaments() {

        const tournaments = await assistantRequest(

            "/api/v1/admin/assistant/tournaments"

        );

        tournamentSelect.replaceChildren();

        tournamentSelect.add(

            new Option(
                "All tournaments",
                "0"
            )

        );

        for (const tournament of tournaments) {

            tournamentSelect.add(

                new Option(

                    `${tournament.name} (#${tournament.id})`,

                    String(tournament.id)

                )

            );

        }

    }


    // ==================================================
    // LOAD CSRF TOKEN
    // ==================================================

    async function loadCsrf() {

        const data = await assistantRequest(
            "/auth/csrf"
        );

        if (!data.csrf_token) {

            throw new Error(
                "Unable to obtain a security token."
            );

        }

        csrfToken = data.csrf_token;

    }


    // ==================================================
    // ASK QUESTION
    // ==================================================

    async function askQuestion(question) {

        question = question.trim();

        if (busy || !csrfToken) {

            return;

        }

        if (
            question.length < 2 ||
            question.length > 3000
        ) {

            status.textContent =
                "Enter a question between 2 and 3000 characters.";

            return;

        }

        clearError();

        const tournamentId = Number(
            tournamentSelect.value
        );

        const selectedTournament =
            tournamentSelect.selectedOptions[0].textContent;

        addMessage(

            "You · " + selectedTournament,

            question,

            "user-message"

        );

        input.value = "";

        setBusy(true);

        try {

            const result = await assistantRequest(

                "/api/v1/admin/assistant/ask",

                {

                    method: "POST",

                    headers: {

                        "Content-Type": "application/json",

                        "X-CSRF-Token": csrfToken

                    },

                    body: JSON.stringify({

                        question: question,

                        tournament_id: tournamentId

                    })

                }

            );

            const message = addMessage(

                "ArenaAI",

                result.answer,

                "ai-message"

            );


            // Generate result table when useful

            if (

                Array.isArray(result.data) &&

                result.data.length > 0 &&

                !["today", "disputes"].includes(
                    result.intent
                )

            ) {

                createResultTable(

                    message,

                    result.data

                );

            }


            // Display answer source

            const source = document.createElement(
                "small"
            );

            source.className = "assistant-source";

            source.textContent =
                result.intent === "unknown"
                    ? result.source
                    : `PostgreSQL · ${result.source}`;

            message.append(source);

            scrollChat();

        } catch (error) {

            addMessage(

                "ArenaAI",

                error.message,

                "ai-message assistant-error"

            );

            input.value = question;

        } finally {

            setBusy(false);

            input.focus();

        }

    }


    // ==================================================
    // SUBMIT QUESTION
    // ==================================================

    form.addEventListener(

        "submit",

        async event => {

            event.preventDefault();

            await askQuestion(
                input.value
            );

        }

    );


    // ==================================================
    // SUGGESTED QUESTIONS
    // ==================================================

    suggestions.forEach(button => {

        button.addEventListener(

            "click",

            async () => {

                await askQuestion(

                    button.dataset.question

                );

            }

        );

    });


    // ==================================================
    // ENTER TO SEND
    // SHIFT + ENTER FOR NEW LINE
    // ==================================================

    input.addEventListener(

        "keydown",

        event => {

            if (

                event.key === "Enter" &&

                !event.shiftKey &&

                !event.isComposing

            ) {

                event.preventDefault();

                form.requestSubmit();

            }

        }

    );


    // ==================================================
    // CLEAR CHAT
    // ==================================================

    clearButton.addEventListener(

        "click",

        () => {

            chat.replaceChildren();

            clearError();

            addMessage(

                "ArenaAI",

                "Chat cleared. What would you like to know?",

                "ai-message"

            );

            input.value = "";

            input.focus();

        }

    );


    // ==================================================
    // INITIALIZE PAGE
    // ==================================================

    setBusy(true);

    status.textContent = "Connecting to ArenaAI…";

    try {

        await loadCsrf();

        await loadTournaments();

        setBusy(false);

        input.focus();

    } catch (error) {

        displayError(error.message);

        status.textContent =
            "Unable to initialize the assistant.";

        sendButton.textContent = "Ask AI";

    }

}


// ======================================================
// INITIALIZE ADMIN AI ASSISTANT PAGE
// ======================================================

if (

    document.body.dataset.role === "admin" &&

    document.body.dataset.page === "assistant"

) {

    initializeArenaAssistant().catch(error => {

        console.error(
            "Assistant initialization failed:",
            error.message
        );

        const box = document.querySelector(
            "#page-error"
        );

        if (box) {

            box.textContent = error.message;

            box.hidden = false;

        }

    });

}

// ======================================================
// AGENTIC AI TOURNAMENT PLANNER
// ======================================================

// ======================================================
// CONVERSATIONAL AI TOURNAMENT PLANNER
// ======================================================

function initializeTournamentPlanner() {

    // ======================================================
    // ELEMENTS
    // ======================================================

    const byId = id => document.getElementById(id);

    const form = byId("ai-form");

    if (!form || form.dataset.boundPlanner) {
        return;
    }

    const input = byId("ai-instruction");

    const send = byId("generate-plan");

    const example = byId("example-plan");

    const preview = byId("ai-plan");

    const actions = byId("ai-actions");

    const approve = byId("approve-plan");

    const discard = byId("discard-plan");

    const status = form.querySelector(".form-status");


    // ======================================================
    // VALIDATE HTML ELEMENTS
    // ======================================================

    if (
        !input ||
        !send ||
        !example ||
        !preview ||
        !actions ||
        !approve ||
        !discard ||
        !status
    ) {

        console.error(
            "Missing tournament planner controls."
        );

        return;
    }

    // Prevent duplicate initialization

    form.dataset.boundPlanner = "true";

    input.minLength = 1;

    input.maxLength = 3000;

    input.readOnly = false;


    // ======================================================
    // API CONFIGURATION
    // ======================================================

    const base = "/api/v1/admin/assistant/plans";


    // ======================================================
    // INDIAN STANDARD TIME
    // ======================================================

    const clock = new Intl.DateTimeFormat(

        "en-IN",

        {
            timeZone: "Asia/Kolkata",
            dateStyle: "medium",
            timeStyle: "short",
            hour12: true
        }

    );


    // ======================================================
    // PLANNER STATE
    // ======================================================

    let memory = null;

    let busy = false;

    let timer;


    // ======================================================
    // SAFE HTML ELEMENT CREATION
    // ======================================================

    function el(tag, text = "", cls = "") {

        const node = document.createElement(tag);

        node.textContent = text;

        node.className = cls;

        return node;
    }


    // ======================================================
    // CREATE CONVERSATION HISTORY
    // ======================================================

    const log = el("div");

    log.id = "planner-conversation";

    log.setAttribute("role", "log");

    log.setAttribute(
        "aria-label",
        "Planner history"
    );

    log.setAttribute(
        "aria-live",
        "polite"
    );

    form.prepend(

        el(
            "p",
            "Recent messages and draft details are sent to Gemini. "
            + "Keep credentials out of this chat.",
            "assistant-note"
        ),

        log

    );


    // ======================================================
    // NEW PLANNER CHAT BUTTON
    // ======================================================

    const fresh = el(

        "button",

        "New planner chat",

        "btn secondary"

    );

    fresh.type = "button";


    // ======================================================
    // RELOAD DRAFT BUTTON
    // ======================================================

    const reload = el(

        "button",

        "Reload draft",

        "btn secondary"

    );

    reload.type = "button";

    example.after(fresh, reload);

    discard.textContent = "Discard plan and clear chat";


    // ======================================================
    // DISPLAY STATUS MESSAGE
    // ======================================================

    function notice(message, error = false) {

        status.textContent = message || "";

        status.style.color = error
            ? "#fca5a5"
            : "";

    }


    // ======================================================
    // CHECK WHETHER PLAN CAN BE APPROVED
    // ======================================================

    function ready() {

        return Boolean(

            memory?.status === "ready" &&

            memory?.plan_id &&

            Date.parse(memory.expires_at) > Date.now()

        );

    }


    // ======================================================
    // ENABLE AND DISABLE CONTROLS
    // ======================================================

    function controls() {

        const closed = memory?.status === "created";

        const blocked = busy || closed;


        // Allow typing again after Gemini responds

        input.disabled = blocked;


        // Allow follow-up instructions

        send.disabled = blocked || !memory;


        // Change button text dynamically

        if (busy) {

            send.textContent = "Please wait…";

        } else if (memory?.turns?.length) {

            send.textContent = "Send revision";

        } else {

            send.textContent = "Generate plan";

        }


        // Change input placeholder dynamically

        if (closed) {

            input.placeholder =
                "Tournament created. Start a new planner chat.";

        } else if (memory?.turns?.length) {

            input.placeholder =
                "Enter your next instruction or modify the schedule…";

        } else {

            input.placeholder =
                "Describe your tournaments or scrims…";

        }


        // Example button

        example.disabled =

            blocked ||

            !memory ||

            Boolean(memory?.turns?.length);


        // New conversation button

        fresh.disabled = busy || !memory;


        // Reload button

        reload.disabled = busy;


        // Show approval controls only for valid plans

        actions.hidden = !ready();


        // Prevent approval while typing an unsent revision

        approve.disabled =

            busy ||

            !ready() ||

            Boolean(input.value.trim());


        // Discard button

        discard.disabled = busy || !ready();

    }


    // ======================================================
    // API REQUEST HANDLER
    // ======================================================

    async function request(

        path,

        method,

        body = null

    ) {

        const controller = new AbortController();


        // Prevent requests from locking the interface forever

        const timeout = setTimeout(

            () => controller.abort(),

            method === "GET" ? 15000 : 90000

        );


        const options = {

            credentials: "same-origin",

            cache: "no-store",

            signal: controller.signal,

            headers: {

                Accept: "application/json"

            }

        };


        // ==================================================
        // HANDLE JSON RESPONSE
        // ==================================================

        async function json(url, init) {

            const response = await fetch(url, init);


            // Handle expired authentication

            if (

                response.status === 401 ||

                response.redirected

            ) {

                window.location.replace("/login");

                throw new Error(
                    "Please sign in again."
                );

            }


            const data = await response.json().catch(
                () => null
            );


            // Handle backend errors

            if (!response.ok) {

                const detail = data?.detail;

                let message =
                    `Request failed (${response.status}).`;


                if (typeof detail === "string") {

                    message = detail;

                } else if (Array.isArray(detail)) {

                    message = detail.map(

                        item => item.msg

                    ).join(" ");

                } else if (detail?.message) {

                    message = detail.message;

                }


                if (response.status === 429) {

                    message =
                        "Too many requests. Please wait before trying again.";

                }


                throw new Error(message);

            }


            if (!data) {

                throw new Error(
                    "Empty server response."
                );

            }


            return data;

        }


        try {

            // ==============================================
            // GET CSRF TOKEN FOR WRITE REQUESTS
            // ==============================================

            if (method !== "GET") {

                const csrfData = await json(

                    "/auth/csrf",

                    options

                );


                if (!csrfData?.csrf_token) {

                    throw new Error(
                        "Missing CSRF token. Please refresh the page."
                    );

                }


                options.headers["X-CSRF-Token"] =
                    csrfData.csrf_token;

            }


            // ==============================================
            // ADD JSON REQUEST BODY
            // ==============================================

            if (body !== null) {

                options.headers["Content-Type"] =
                    "application/json";

                options.body = JSON.stringify(body);

            }


            // ==============================================
            // SEND REQUEST TO FASTAPI
            // ==============================================

            return await json(

                base + path,

                {

                    ...options,

                    method: method

                }

            );

        } finally {

            clearTimeout(timeout);

        }

    }


    // ======================================================
    // RENDER TOURNAMENT PLAN
    // ======================================================

    function renderPlans(plans) {

        preview.replaceChildren();

        preview.className = "";


        let totalSlots = 0;

        let totalGroups = 0;

        let totalMatches = 0;


        // ==================================================
        // LOOP THROUGH ALL GENERATED TOURNAMENTS
        // ==================================================

        for (const plan of plans) {

            const tournament = plan.tournament;

            totalSlots += tournament.capacity;


            const card = el("section");


            // Tournament name

            card.append(

                el(

                    "h3",

                    tournament.name

                )

            );


            // Tournament details

            card.append(

                el(

                    "p",

                    `${tournament.capacity} squads · ` +

                    `${plan.interval_minutes} min interval · ` +

                    `Registration ${tournament.registration_status}`

                )

            );


            // Tournament rules

            if (tournament.rules) {

                card.append(

                    el(

                        "p",

                        `Rules: ${tournament.rules}`

                    )

                );

            }


            // ==============================================
            // LOOP THROUGH ROUNDS
            // ==============================================

            for (const round of tournament.rounds) {

                const teamCount =

                    round.teams ?? tournament.capacity;


                const groupCount = Math.ceil(

                    teamCount / 12

                );


                totalGroups += groupCount;


                totalMatches +=

                    groupCount * round.matches.length;


                card.append(

                    el(

                        "p",

                        `${round.name} · ` +

                        `${groupCount} groups · ` +

                        `${round.matches.length} matches per group`

                    )

                );


                // ==========================================
                // CREATE MATCH TABLE
                // ==========================================

                const wrapper = el(

                    "div",

                    "",

                    "table-wrap"

                );


                const table = el("table");


                const heading = table

                    .createTHead()

                    .insertRow();


                const columns = [

                    "Match",

                    "Start (IST)",

                    "Map"

                ];


                for (const title of columns) {

                    const th = el("th", title);

                    th.scope = "col";

                    heading.append(th);

                }


                const rows = table.createTBody();


                // ==========================================
                // DISPLAY EACH MATCH
                // ==========================================

                round.matches.forEach(

                    (match, index) => {

                        const row = rows.insertRow();


                        row.append(

                            el(

                                "td",

                                `Match ${index + 1}`

                            ),

                            el(

                                "td",

                                clock.format(

                                    new Date(match.starts_at)

                                )

                            ),

                            el(

                                "td",

                                match.map

                            )

                        );

                    }

                );


                wrapper.append(table);

                card.append(wrapper);

            }


            preview.append(card);

        }


        // ==================================================
        // PLAN SUMMARY
        // ==================================================

        preview.prepend(

            el(

                "h3",

                "Plan summary"

            ),

            el(

                "p",

                `${plans.length} scrims · ` +

                `${totalSlots} slots · ` +

                `${totalGroups} groups · ` +

                `${totalMatches} matches`

            )

        );

    }


    // ======================================================
    // DISPLAY SAVED MEMORY AND AI RESPONSE
    // ======================================================

    function display(data) {

        if (!data?.revision) {

            throw new Error(

                "Planner API did not return a revision. " +

                "Check your updated assistant.py backend."

            );

        }


        // Clear previous approval timer

        clearTimeout(timer);


        // Store latest server state

        memory = data;


        // Clear existing visible conversation

        log.replaceChildren();


        // ==================================================
        // RESTORE CONVERSATION HISTORY
        // ==================================================

        for (const turn of data.turns ?? []) {

            const mine = turn.role === "admin";


            const box = el(

                "div",

                "",

                "assistant-message " +

                (mine ? "user-message" : "ai-message")

            );


            box.append(

                el(

                    "strong",

                    mine ? "You" : "ArenaAI"

                ),

                el(

                    "p",

                    turn.text

                )

            );


            log.append(box);

        }


        // Scroll to the latest message

        log.scrollTop = log.scrollHeight;


        // ==================================================
        // RESET PREVIEW
        // ==================================================

        preview.className = "empty";

        preview.textContent =

            data.message ||

            "Describe a scrim to begin.";


        // ==================================================
        // DISPLAY GENERATED SCHEDULE
        // ==================================================

        if (data.plans?.length) {

            renderPlans(data.plans);

        }


        // ==================================================
        // DISPLAY SCHEDULING CONFLICTS
        // ==================================================

        if (data.conflicts?.length) {

            const list = el("ul");


            for (const issue of data.conflicts) {

                list.append(

                    el("li", issue)

                );

            }


            preview.prepend(list);

        }


        // ==================================================
        // TOURNAMENT CREATED SUCCESSFULLY
        // ==================================================

        if (data.status === "created") {

            preview.className = "";


            for (const event of data.tournaments ?? []) {

                const link = el(

                    "a",

                    event.name,

                    "btn secondary"

                );


                link.href =

                    "/admin-rounds.html?tournament=" +

                    encodeURIComponent(event.id);


                link.style.margin = "8px";


                preview.append(link);

            }

        }


        // ==================================================
        // DISPLAY RESPONSE MESSAGE
        // ==================================================

        notice(

            data.message || "",

            ["expired", "conflict"].includes(data.status)

        );


        // ==================================================
        // AUTOMATIC APPROVAL EXPIRY
        // ==================================================

        if (ready()) {

            const remaining =

                Date.parse(data.expires_at) - Date.now();


            timer = setTimeout(

                () => {

                    controls();

                    notice(

                        "Approval expired. " +

                        "Send a revision to refresh the draft.",

                        true

                    );

                },

                remaining + 50

            );

        }

    }


    // ======================================================
    // EXECUTE PLANNER REQUEST
    // ======================================================

    async function run(

        path,

        method,

        body = null

    ) {

        // Prevent duplicate submissions

        if (busy) {
            return;
        }


        busy = true;

        controls();


        notice(

            method === "GET"

                ? "Loading saved conversation…"

                : "Processing your instruction…"

        );


        try {

            // ==============================================
            // SEND REQUEST
            // ==============================================

            const result = await request(

                path,

                method,

                body

            );


            // ==============================================
            // DISPLAY UPDATED MEMORY
            // ==============================================

            display(result);


            // Clear input only after a successful response

            if (method !== "GET") {

                input.value = "";

            }

        } catch (error) {

            console.error(

                "Tournament planner error:",

                error

            );


            clearTimeout(timer);


            // Prevent approving an outdated draft

            memory = null;


            preview.className = "empty";

            preview.textContent =

                "Reload the saved draft before continuing.";


            const message =

                error.name === "AbortError"

                    ? "Request timed out."

                    : error.message;


            notice(

                message +

                " Click Reload draft before retrying.",

                true

            );

        } finally {

            // ==============================================
            // IMPORTANT
            // ALWAYS RELEASE THE INPUT AFTER THE REQUEST
            // ==============================================

            busy = false;

            controls();


            if (

                !input.disabled &&

                method !== "GET"

            ) {

                input.focus({

                    preventScroll: true

                });

            }

        }

    }


    // ======================================================
    // INPUT CHANGE HANDLER
    // ======================================================

    input.addEventListener(

        "input",

        controls

    );


    // ======================================================
    // SUBMIT FIRST PROMPT OR FOLLOW-UP PROMPT
    // ======================================================

    form.onsubmit = event => {

        event.preventDefault();


        if (

            busy ||

            !memory ||

            memory.status === "created"

        ) {

            return;

        }


        const instruction = input.value.trim();


        if (!instruction) {

            notice(

                "Enter an instruction.",

                true

            );

            return;

        }


        // Send the latest revision with every prompt

        return run(

            "",

            "POST",

            {

                instruction: instruction,

                revision: memory.revision

            }

        );

    };


    // ======================================================
    // ENTER TO SEND
    // SHIFT + ENTER FOR NEW LINE
    // ======================================================

    input.addEventListener(

        "keydown",

        event => {

            if (

                event.key === "Enter" &&

                !event.shiftKey &&

                !event.isComposing

            ) {

                event.preventDefault();


                if (!send.disabled) {

                    form.requestSubmit();

                }

            }

        }

    );


    // ======================================================
    // EXAMPLE PROMPT
    // ======================================================

    example.onclick = () => {

        input.value =

            "Create a scrim tomorrow at 8 PM IST " +

            "for 12 squads with 3 matches " +

            "30 minutes apart on Bermuda, " +

            "Kalahari and Alpine.";


        controls();

        input.focus();

    };


    // ======================================================
    // APPROVE TOURNAMENT PLAN
    // ======================================================

    approve.onclick = () => {

        if (

            busy ||

            !ready() ||

            input.value.trim()

        ) {

            return;

        }


        const confirmed = window.confirm(

            "Create all displayed tournaments " +

            "and open registration?"

        );


        if (!confirmed) {
            return;
        }


        return run(

            `/${memory.plan_id}/approve`,

            "POST",

            {

                revision: memory.revision

            }

        );

    };


    // ======================================================
    // DISCARD CURRENT PLAN
    // ======================================================

    discard.onclick = () => {

        if (busy || !ready()) {
            return;
        }


        const confirmed = window.confirm(

            "Discard this draft and clear planner history?"

        );


        if (!confirmed) {
            return;
        }


        return run(

            `/${memory.plan_id}`,

            "DELETE"

        );

    };


    // ======================================================
    // START NEW PLANNER CONVERSATION
    // ======================================================

    fresh.onclick = () => {

        if (busy || !memory) {
            return;
        }


        const confirmed = window.confirm(

            "Clear this planner conversation and " +

            "any unapproved draft? " +

            "Created tournaments will remain unchanged."

        );


        if (!confirmed) {
            return;
        }


        return run(

            "/reset",

            "POST",

            {

                revision: memory.revision

            }

        );

    };


    // ======================================================
    // RELOAD SAVED DRAFT
    // ======================================================

    reload.onclick = () => {

        return run(

            "/current",

            "GET"

        );

    };


    // ======================================================
    // RESTORE MEMORY AFTER BROWSER BACK NAVIGATION
    // ======================================================

    window.addEventListener(

        "pageshow",

        event => {

            if (event.persisted) {

                run(

                    "/current",

                    "GET"

                );

            }

        }

    );


    // ======================================================
    // INITIALIZE PLANNER AND RESTORE DATABASE MEMORY
    // ======================================================

    return run(

        "/current",

        "GET"

    );

}


// ======================================================
// INITIALIZE TOURNAMENT PLANNER PAGE
// ======================================================

if (

    document.body.dataset.role === "admin" &&

    document.body.dataset.page === "assistant"

) {

    initializeTournamentPlanner();

}

// ======================================================
// Squad booking and registration history. Reuses the existing session helpers.
if (document.body.dataset.role === "player") {
    const element = (tag, value, classes = "") => {
        const el = document.createElement(tag);
        el.textContent = value ?? "—";
        el.className = classes;
        return el;
    };
    const button = (label, action, classes = "btn secondary") => {
        const el = element("button", label, classes);
        el.type = "button";
        el.addEventListener("click", action);
        return el;
    };
    const slotName = n => "Slot " + String(n).padStart(2, "0");
    const clearError = () => $("#page-error")?.setAttribute("hidden", "");
    async function changeBooking(path, method, payload) {
        const csrf = await getJSON("/auth/csrf");
        if (!csrf.csrf_token) throw new Error("Sign in again to continue.");
        const headers = {"X-CSRF-Token": csrf.csrf_token};
        if (payload) headers["Content-Type"] = "application/json";
        const res = await fetch(path, {
            method, credentials: "same-origin", headers,
            body: payload ? JSON.stringify(payload) : undefined
        });
        if (res.status === 401) location.replace("/login");
        const result = await res.json().catch(() => null);
        if (!res.ok || !result?.success) {
            const message = typeof result?.detail === "string" ? result.detail :
                "Could not verify the change. Check My bookings before retrying.";
            throw new Error(message);
        }
        return result;
    }

    function startSlotSelection() {
        const select = $("#booking-team"), grid = $("#slot-grid"), confirm = $("#confirm-booking");
        const summary = $("#booking-summary"), info = $("#booking-info"), status = $("#booking-status");
        const params = new URLSearchParams(location.search);
        const id = Number(params.get("tournament") || params.get("tournament_id") ||
                          params.get("event_id") || params.get("id"));
        let event, choice = null, busy = false;

        function render() {
            const team = select.selectedOptions[0];
            const mine = event.slots.find(s => s.mine != null && String(s.mine) === team?.value);
            grid.replaceChildren();
            for (const s of event.slots) {
                const own = s.mine != null;
                const selected = choice === s.number;
                const state = own ? "mine" : !s.available ?
                    (s.status === "Disabled" ? "unavailable" : "occupied") :
                    selected ? "selected" : "available";
                const el = button("", () => {
                    choice = s.number;
                    status.textContent = "";
                    render();
                    grid.querySelector('[aria-pressed="true"]')?.focus();
                }, "slot " + state);
                el.append(element("strong", slotName(s.number)),
                          element("small", own ? "Your booking" : selected ? "Selected" : s.status));
                el.disabled = busy || !team || !!mine || own || !s.available;
                el.setAttribute("aria-pressed", String(selected));
                grid.append(el);
            }
            confirm.disabled = busy || !team || !!mine || choice === null;
            select.disabled = busy || !team;
            summary.className = "empty";
            summary.textContent = !team ? "Create a squad first." : mine ?
                "Your squad already booked " + slotName(mine.number) + "." : "Select an available slot.";
            if (!team || mine || choice === null) return;
            summary.className = "";
            summary.replaceChildren();
            for (const [label, value] of [["Tournament",event.name],["Squad",team.text],
                ["Slot",slotName(choice)],["Start (IST)",when(event.starts)],["Entry fee","₹" + (event.fee ?? 0)]]) {
                const line = element("div", "", "booking-detail");
                line.append(element("span",label),element("strong",value));
                summary.append(line);
            }
        }
        async function load() {
            clearError();
            grid.replaceChildren();
            confirm.disabled = select.disabled = true;
            choice = null;
            if (!Number.isSafeInteger(id) || id <= 0) {
                info.textContent = "Select a scrim from Browse tournaments first.";
                return;
            }
            const data = await getJSON("/api/v1/player/scrims");
            event = data.events.find(e => Number(e.id) === id);
            if (!event) {
                info.textContent = "This scrim is unavailable or registration has closed.";
                summary.textContent = "Check My bookings for existing registrations.";
                return;
            }
            info.replaceChildren(element("h3",event.name),element("p",when(event.starts) + " IST"),
                element("p",event.slots.filter(s=>s.available).length+" of "+event.slots.length+" slots available"));
            if (event.rules) info.append(element("p",event.rules));
            const previous = select.value;
            select.replaceChildren(...data.teams.map(t=>new Option(t.name, String(t.id))));
            if (data.teams.some(t=>String(t.id) === previous)) select.value = previous;
            $("#create-team-message").hidden = !!data.teams.length;
            render();
        }
        select.onchange = () => {choice = null; render();};
        confirm.onclick = async () => {
            if (busy || confirm.disabled || choice === null) return;
            busy = true;
            render();
            status.textContent = "Booking…";
            try {
                const answer = await changeBooking("/api/v1/player/scrims/"+id+"/bookings","POST",
                    {team_id:Number(select.value),slot:choice});
                if (!answer.id) throw new Error("Check My bookings before retrying.");
                location.replace("/player-bookings.html?booked="+encodeURIComponent(answer.id));
            } catch (error) {
                busy = false;
                status.className = "error";
                status.textContent = error.message;
                await load().catch(e=>showError(e.message));
            }
        };
        const refresh = () => load().catch(e=>{info.textContent="Could not load this scrim.";showError(e.message);});
        refresh();
        window.addEventListener("pageshow",e=>{if(e.persisted) refresh();});
    }

    function startHistory() {
        const tbody = $("#my-bookings"), note = $("#history-status"), panel = $("#schedule-panel");
        const refresh = $("#refresh-bookings");
        let loading = false;
        const empty = (body,text) => {
            body.replaceChildren();
            const cell = body.insertRow().insertCell();
            cell.colSpan = 6;
            cell.className = "empty";
            cell.textContent = text;
        };
        function schedule(b) {
            $("#schedule-title").textContent = b.tournament_name + " · " + b.team_name;
            const body = $("#booking-matches");
            body.replaceChildren();
            if (!b.matches?.length) empty(body,"No matches assigned yet.");
            for (const m of b.matches || []) {
                const row = body.insertRow();
                for (const v of [m.round,m.group,m.number,when(m.starts_at),m.map,m.status])
                    row.insertCell().textContent = v ?? "—";
            }
            panel.hidden = false;
            panel.focus();
        }
        async function cancel(b) {
            if (loading || !window.confirm("Cancel " + slotName(b.slot) + " for " +
                b.team_name + " in " + b.tournament_name + "? Your squad will lose its place.")) return;
            loading = refresh.disabled = true;
            note.textContent = "Cancelling…";
            let failure, notice;
            try {
                await changeBooking("/api/v1/me/bookings/"+encodeURIComponent(b.id),"DELETE");
                notice = "Booking cancelled.";
            } catch (error) { failure = error.message; }
            loading = false;
            await load(notice);
            if (failure) showError(failure);
        }
        async function load(notice = "") {
            if (loading) return;
            clearError();
            loading = refresh.disabled = true;
            panel.hidden = true;
            note.textContent = "";
            empty(tbody,"Loading bookings…");
            try {
                const data = await getJSON("/api/v1/me/bookings");
                const rows = Array.isArray(data) ? data : data.bookings;
                if (!Array.isArray(rows)) throw new Error("Unexpected booking history response.");
                const recent = new URLSearchParams(location.search).get("booked");
                tbody.replaceChildren();
                if (!rows.length) empty(tbody,"No bookings found for this account.");
                for (const b of rows) {
                    const row = tbody.insertRow();
                    const active = b.status === "confirmed" && !["cancelled","completed"].includes(b.tournament_status);
                    const state = b.status === "confirmed" && !active ? b.tournament_status : b.status;
                    for (const v of [b.tournament_name,when(b.starts_at),slotName(b.slot),b.team_name,state])
                        row.insertCell().textContent = v ?? "—";
                    const actions = row.insertCell();
                    if (b.status === "confirmed") actions.append(button("Schedule",()=>schedule(b)));
                    if (active) {
                        const link = element("a","Room credentials","btn secondary");
                        link.href = "/player-credentials.html";
                        actions.append(link);
                    }
                    if (b.can_cancel && active) actions.append(button("Cancel booking",()=>cancel(b)));
                    if (!actions.childElementCount) actions.textContent = "—";
                    if (String(b.id) === recent && active) {
                        row.classList.add("just-booked");
                        if (!notice) notice = "Booking confirmed for " + b.tournament_name + ".";
                    }
                }
                note.textContent = notice;
                if (recent) history.replaceState(null,"",location.pathname);
            } catch (error) {
                note.textContent = notice;
                empty(tbody,"Could not load bookings. Use Refresh to retry.");
                showError(error.message);
            } finally { loading = refresh.disabled = false; }
        }
        refresh.onclick = () => load();
        load();
        window.addEventListener("pageshow",e=>{if(e.persisted) load();});
    }

    if (document.body.dataset.page === "booking" && $("#booking-team")) startSlotSelection();
    if (document.body.dataset.page === "bookings" && $("#my-bookings")) startHistory();
}
