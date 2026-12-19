import { api, setCsrf } from "./api.js";


// ======================================================
// DOM ELEMENTS
// ======================================================

const $ = selector => document.querySelector(selector);

const grid = $("#tournament-cards");

const search = $("#search");

const message = $("#page-error");

const typeFilter = $("#type-filter");

const API_PATH = "/player/scrims";


// ======================================================
// GLOBAL VARIABLES
// ======================================================

let events = [];

let busy = false;

let csrfToken = "";


// ======================================================
// SQUAD SELECTION
// ======================================================

const team = document.createElement("select");

team.id = "team-select";

team.setAttribute("aria-label", "Select squad");


typeFilter.parentElement.replaceChildren(

    "Your squad",

    team

);


// ======================================================
// REFRESH BUTTON
// ======================================================

const refresh = document.createElement("button");

refresh.type = "button";

refresh.className = "btn secondary";

refresh.textContent = "Refresh slots";

$(".head-actions").append(refresh);


// ======================================================
// DATE AND TIME FORMAT
// ======================================================

function formatDate(value) {

    return new Date(value).toLocaleString(

        "en-IN",

        {

            timeZone: "Asia/Kolkata",

            dateStyle: "medium",

            timeStyle: "short",

            hour12: true

        }

    );

}


// ======================================================
// CREATE HTML ELEMENTS
// ======================================================

function add(parent, tag, text, className = "") {

    const element = document.createElement(tag);

    element.className = className;

    element.textContent = text;

    parent.append(element);

    return element;

}


// ======================================================
// DISPLAY MESSAGE
// ======================================================

function notice(text, success = false) {

    message.textContent = text;

    message.hidden = !text;

    message.style.color = success
        ? "var(--accent)"
        : "var(--danger)";

    message.style.background = success
        ? "var(--accent-bg)"
        : "";

}


// ======================================================
// SIDEBAR
// ======================================================

const sidebar = $("#sidebar");

const toggleSidebar = $("#toggle-sidebar");

const closeSidebar = $("#close-sidebar");

const overlay = $("#overlay");

const mobile = window.matchMedia(
    "(max-width:760px)"
);


function setSidebar(open) {

    document.body.classList.toggle(

        "nav-open",

        mobile.matches && open

    );

    document.body.classList.toggle(

        "sidebar-hidden",

        !mobile.matches && !open

    );

    overlay.hidden = !(mobile.matches && open);

    sidebar.inert = !open;

    toggleSidebar.setAttribute(

        "aria-expanded",

        String(open)

    );

}


toggleSidebar.onclick = () => {

    setSidebar(sidebar.inert);

};


closeSidebar.onclick = () => {

    setSidebar(false);

};


overlay.onclick = () => {

    setSidebar(false);

};


mobile.addEventListener("change", () => {

    setSidebar(!mobile.matches);

});


document.addEventListener("keydown", event => {

    if (

        event.key === "Escape" &&

        mobile.matches

    ) {

        setSidebar(false);

    }

});


setSidebar(!mobile.matches);


// ======================================================
// VERIFY PLAYER LOGIN
// ======================================================

async function checkPlayerSession() {

    const response = await fetch(

        "/auth/me",

        {

            credentials: "include",

            cache: "no-store"

        }

    );


    if (!response.ok) {

        window.location.replace("/login");

        return false;

    }


    const user = await response.json();


    if (user.role !== "player") {

        window.location.replace(
            "/admin-dashboard.html"
        );

        return false;

    }


    $("#session-name").textContent = user.full_name;


    const avatar = $(".avatar");

    if (avatar) {

        avatar.textContent = user.full_name
            .charAt(0)
            .toUpperCase();

    }


    // Get CSRF token

    const csrfResponse = await fetch(

        "/auth/csrf",

        {

            credentials: "include",

            cache: "no-store"

        }

    );


    if (!csrfResponse.ok) {

        throw new Error(
            "Unable to verify your session."
        );

    }


    const csrfData = await csrfResponse.json();


    csrfToken = csrfData.csrf_token;

    if (!csrfToken) {

        throw new Error(
            "Missing security token."
        );

    }


    setCsrf(csrfToken);


    return true;

}


// ======================================================
// LOGOUT
// ======================================================

$("#logout").onclick = async () => {

    try {

        const formData = new FormData();

        formData.append(

            "csrf_token",

            csrfToken

        );


        const response = await fetch(

            "/auth/logout",

            {

                method: "POST",

                credentials: "include",

                body: formData

            }

        );


        if (!response.ok) {

            throw new Error(
                "Unable to sign out."
            );

        }


        window.location.replace("/login");

    } catch (error) {

        notice(error.message);

    }

};


// ======================================================
// FETCH AVAILABLE SCRIMS
// ======================================================

async function loadScrims() {

    const previousTeam = team.value;


    const data = await api(API_PATH);


    // Load player's squads

    team.replaceChildren(

        ...data.teams.map(squad =>

            new Option(

                squad.name,

                squad.id

            )

        )

    );


    // Preserve previously selected squad

    if (

        data.teams.some(

            squad => String(squad.id) === previousTeam

        )

    ) {

        team.value = previousTeam;

    }


    events = data.events;

}


// ======================================================
// DISPLAY AVAILABLE SCRIMS
// ======================================================

function renderScrims() {

    grid.replaceChildren();


    const teamId = Number(team.value);


    // Check squad availability

    if (!teamId) {

        const paragraph = add(

            grid,

            "p",

            "Create a squad before booking a slot. ",

            "muted"

        );


        const createTeamLink = add(

            paragraph,

            "a",

            "Create squad",

            "text-link"

        );


        createTeamLink.href = "/player-myteam.html";

    }


    // Search tournaments

    const searchValue = search.value
        .trim()
        .toLowerCase();


    const filteredEvents = events.filter(

        event => event.name
            .toLowerCase()
            .includes(searchValue)

    );


    // No available scrims

    if (filteredEvents.length === 0) {

        add(

            grid,

            "p",

            "No available scrims found.",

            "empty"

        );

        return;

    }


    // Generate every scrim card

    for (const event of filteredEvents) {

        const card = add(

            grid,

            "article",

            "",

            "event-card"

        );


        // Find existing booking

        const myBooking = event.slots.find(

            slot => slot.mine === teamId

        );


        // Count available slots

        const availableSlots = event.slots.filter(

            slot => slot.available

        ).length;


        // Count booked slots

        const bookedSlots = event.slots.filter(

            slot => slot.status === "Booked"

        ).length;


        // ==============================================
        // SCRIM HEADER
        // ==============================================

        const header = add(

            card,

            "div",

            "",

            "event-top"

        );


        add(

            header,

            "span",

            "Scrim · Squad",

            "muted"

        );


        add(

            header,

            "span",

            availableSlots > 0 ? "Open" : "Full",

            availableSlots > 0
                ? "badge active"
                : "badge cancelled"

        );


        // Tournament name

        add(

            card,

            "h3",

            event.name

        );


        // Match starting time

        add(

            card,

            "p",

            "Starts " +
            formatDate(event.starts) +
            " IST"

        );


        // Registration closing time

        add(

            card,

            "p",

            "Registration closes " +
            formatDate(event.closes) +
            " IST",

            "muted"

        );


        // Entry fee

        add(

            card,

            "p",

            Number(event.fee) === 0

                ? "Free entry"

                : "Entry fee ₹" + event.fee

        );


        // Slot availability

        add(

            card,

            "p",

            `${availableSlots} available · ` +

            `${bookedSlots}/${event.slots.length} booked`

        );


        // ==============================================
        // SLOT PROGRESS BAR
        // ==============================================

        const progress = add(

            card,

            "div",

            "",

            "progress"

        );


        const progressBar = add(

            progress,

            "span",

            ""

        );


        progressBar.style.width =

            `${(bookedSlots / event.slots.length) * 100}%`;


        // Tournament rules

        if (event.rules) {

            const rules = document.createElement(
                "details"
            );

            add(

                rules,

                "summary",

                "Tournament rules"

            );

            add(

                rules,

                "p",

                event.rules,

                "muted"

            );

            card.append(rules);

        }


        // ==============================================
        // EXISTING BOOKING MESSAGE
        // ==============================================

        if (myBooking) {

            add(

                card,

                "p",

                `Your squad booked Slot ${myBooking.number}`,

                "badge active"

            );

        }


        // ==============================================
        // SLOT GRID
        // ==============================================

        const slotGrid = add(

            card,

            "div",

            "",

            "slots"

        );


        // ==============================================
        // CREATE BOOKING BUTTON
        // ==============================================

        const confirmButton = add(

            card,

            "button",

            myBooking

                ? "Already booked"

                : availableSlots

                    ? "Choose a slot"

                    : "Slots full",

            "btn primary"

        );


        confirmButton.type = "button";

        confirmButton.disabled = true;


        let selectedSlot = null;


        // ==============================================
        // GENERATE INDIVIDUAL SLOTS
        // ==============================================

        for (const slot of event.slots) {

            const slotButton = add(

                slotGrid,

                "button",

                "Slot " +
                String(slot.number).padStart(2, "0"),

                "slot"

            );


            slotButton.type = "button";


            add(

                slotButton,

                "small",

                slot.status

            );


            // Disable unavailable slots

            slotButton.disabled =

                !teamId ||

                Boolean(myBooking) ||

                !slot.available ||

                busy;


            slotButton.setAttribute(

                "aria-pressed",

                "false"

            );


            // ==========================================
            // SELECT SLOT
            // ==========================================

            slotButton.onclick = () => {

                if (busy) {

                    return;

                }


                notice("");


                // Remove previous selection

                for (const button of slotGrid.children) {

                    button.classList.toggle(

                        "selected",

                        button === slotButton

                    );


                    button.setAttribute(

                        "aria-pressed",

                        String(button === slotButton)

                    );

                }


                selectedSlot = slot.number;


                confirmButton.textContent =

                    `Confirm slot ${selectedSlot}`;


                confirmButton.disabled = false;

            };

        }


        // ==============================================
        // CONFIRM SELECTED SLOT
        // ==============================================

        confirmButton.onclick = () => {

            reserveSlot(

                event.id,

                teamId,

                selectedSlot

            );

        };

    }

}


// ======================================================
// BOOK SLOT
// ======================================================

async function reserveSlot(

    eventId,

    teamId,

    slotNumber

) {

    if (

        busy ||

        !teamId ||

        !slotNumber ||

        !csrfToken

    ) {

        return;

    }


    busy = true;

    team.disabled = true;

    refresh.disabled = true;

    search.disabled = true;

    grid.inert = true;


    notice("Processing your booking...");


    let resultMessage = "";

    let success = false;


    try {

        const result = await api(

            `${API_PATH}/${eventId}/bookings`,

            {

                method: "POST",

                body: {

                    team_id: teamId,

                    slot: slotNumber

                }

            }

        );


        resultMessage =

            `Slot ${result.slot} booked successfully. ` +

            `Booking ID: ${result.id}`;


        success = true;

    } catch (error) {

        if (error.status === 401) {

            window.location.replace("/login");

            return;

        }


        resultMessage = error.message ||

            "Unable to confirm your booking.";

    }


    // Refresh availability after every attempt

    try {

        await loadScrims();

    } catch {

        events = [];

        resultMessage +=

            " Refresh to check the latest availability.";

    }


    busy = false;

    grid.inert = false;

    team.disabled = false;

    refresh.disabled = false;

    search.disabled = false;


    renderScrims();


    notice(

        resultMessage,

        success

    );

}


// ======================================================
// SEARCH AND SQUAD FILTER
// ======================================================

search.addEventListener(

    "input",

    renderScrims

);


team.addEventListener(

    "change",

    () => {

        notice("");

        renderScrims();

    }

);


// ======================================================
// REFRESH SLOT AVAILABILITY
// ======================================================

refresh.onclick = async () => {

    if (busy) {

        return;

    }


    busy = true;

    refresh.disabled = true;

    grid.inert = true;


    try {

        await loadScrims();

        notice("");

    } catch (error) {

        events = [];

        notice(error.message);

    } finally {

        busy = false;

        refresh.disabled = false;

        grid.inert = false;

        renderScrims();

    }

};


// ======================================================
// INITIALIZE PAGE
// ======================================================

async function initializePage() {

    refresh.disabled = true;

    try {

        grid.textContent = "Loading available scrims...";


        const authenticated = await checkPlayerSession();


        if (!authenticated) {

            return;

        }


        await loadScrims();


        renderScrims();

    } catch (error) {

        grid.replaceChildren();

        notice(error.message);

    } finally {

        refresh.disabled = false;

    }

}


initializePage();