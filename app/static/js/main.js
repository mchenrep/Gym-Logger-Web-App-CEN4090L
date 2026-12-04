/* ---- Alert Fade Out ---- */
function alertFadeOut() {
    // Find all success and info alert messages on the page
    const flashMessages = document.querySelectorAll(
        ".flash-messages .alert-success, .flash-messages .alert-info" // Danger/error are excluded so they stay visible
    );

    flashMessages.forEach((message) => {
        setTimeout(() => {
            message.classList.add("fade-out"); // Transition to the 0 opacity version

            message.addEventListener("transitionend", () => { 
                message.remove();
            });
        }, 4000); // Wait 4 seconds before fading out
    });
}

/* ---- Data Confirm Message ---- */
function dataConfirm() {
    // Find every form on the page that has a data-confirm attribute
    const confirmForms = document.querySelectorAll("form[data-confirm]");

    // Add confirmation popup to each matching form
    confirmForms.forEach((form) => {

        form.addEventListener("submit", (event) => {
            const message = form.dataset.confirm;

            // If the user clicks Cancel, prevent the form from submitting
            if (message && !window.confirm(message)) {
                event.preventDefault();
            }
        });
    });
}

function sidebarToggle() {
    const toggle = document.getElementById('sidebar-toggle');
    const root = document.documentElement;
    const backdrop = document.getElementById('sidebar-backdrop');
    const smallScreen = window.matchMedia('(max-width: 720px)');

    if (localStorage.getItem('sidebarCollapsed') === 'true') {
        root.classList.add('sidebar-collapsed');
    }

    toggle.addEventListener('click', () => {
        if (smallScreen.matches) {
            root.classList.toggle('sidebar-open');
        } 
        else {
            const collapsed = root.classList.toggle('sidebar-collapsed');
            localStorage.setItem('sidebarCollapsed', String(collapsed));
        }
    });

    backdrop.addEventListener('click', () => { 
        root.classList.remove('sidebar-open');
    });

    smallScreen.addEventListener('change', () => {
        root.classList.remove('sidebar-open');
    });
}

/* ---- Timer Time Format ---- */
function formatTime(totalSeconds) {
    // Turn seconds into a clock, ex: 75 -> "1:15" and 3725 -> "1:02:05"
    const hours = Math.floor(totalSeconds / 3600);
    const minutes = Math.floor(totalSeconds / 60) % 60;
    const seconds = String(totalSeconds % 60).padStart(2, "0");

    if (hours > 0) {
        return hours + ":" + String(minutes).padStart(2, "0") + ":" + seconds;
    }

    return minutes + ":" + seconds;
}

/* ---- Timer Storage ---- */
function readStorage(storage, key) {
    // Browser storage can be blocked (ex: private browsing), so the timers still work without it
    try {
        return storage.getItem(key);
    }
    catch {
        return null;
    }
}

function writeStorage(storage, key, value) {
    try {
        if (value === null) {
            storage.removeItem(key);
        }
        else {
            storage.setItem(key, value);
        }
    }
    catch {
        // Storage is blocked, so the value just isn't remembered
    }
}

/* ---- Rest Over Beep ---- */
function playBeep() {
    try {
        const audio = new AudioContext();
        const tone = audio.createOscillator();
        const volume = audio.createGain();

        volume.gain.value = 0.2; // Keep the beep quiet
        tone.frequency.value = 880;

        tone.connect(volume).connect(audio.destination);
        tone.start();
        tone.stop(audio.currentTime + 0.4); // Beep for 0.4 seconds
    }
    catch {
        // No sound available, the on-screen alert still shows
    }
}

/* ---- Workout + Rest Timers (#52) ---- */
function workoutTimers() {
    // Find the timer card (templates/workouts/_timers.html), only workouts in progress have one
    const timers = document.querySelector(".workout-timers");

    if (!timers) {
        return;
    }

    const startedAt = Date.parse(timers.dataset.startedAt);
    const restKey = "restEndsAt:" + timers.dataset.timerKey; // One rest countdown per workout
    const elapsedOutput = document.getElementById("workout-elapsed");
    const restOutput = document.getElementById("rest-remaining");
    const restStatus = document.getElementById("rest-status");
    const restLength = document.getElementById("rest-length");
    const restStart = document.getElementById("rest-start");
    const restAdd = document.getElementById("rest-add");
    const restSkip = document.getElementById("rest-skip");
    const pageTitle = document.title;
    const idleMessage = restStatus.textContent;

    // Use the rest length the user picked last time (saved in localStorage)
    const savedLength = readStorage(localStorage, "restSeconds");

    if (savedLength && restLength.querySelector('option[value="' + savedLength + '"]')) {
        restLength.value = savedLength;
    }

    // A running countdown is saved in sessionStorage, so it keeps going after "Add set" reloads the page
    let restEndsAt = Number(readStorage(sessionStorage, restKey)) || null;

    // If the rest ended over a minute ago (ex: the page was closed), don't announce it now
    if (restEndsAt !== null && restEndsAt < Date.now() - 60000) {
        restEndsAt = null;
        writeStorage(sessionStorage, restKey, null);
    }

    function setRest(endsAt) {
        restEndsAt = endsAt;
        writeStorage(sessionStorage, restKey, endsAt);

        timers.classList.remove("rest-done");
        document.title = pageTitle;

        if (endsAt === null) {
            restStatus.textContent = idleMessage;
        }
        else {
            restStatus.textContent = "Resting...";
        }

        tick();
    }

    function finishRest() {
        restEndsAt = null;
        writeStorage(sessionStorage, restKey, null);

        restOutput.textContent = "0:00";
        restAdd.disabled = true;
        restSkip.disabled = true;

        timers.classList.add("rest-done"); // Turns the rest timer green
        restStatus.textContent = "Rest is over. Time for your next set!";
        document.title = "Rest over! - " + pageTitle;

        // Browsers only allow sound and vibration once the user has clicked or typed on the page
        if (!navigator.userActivation || navigator.userActivation.hasBeenActive) {
            playBeep();

            if (navigator.vibrate) {
                navigator.vibrate([200, 100, 200]);
            }
        }
    }

    function tick() {
        // Times come from timestamps, so they stay right after a reload or in a background tab
        const now = Date.now();
        elapsedOutput.textContent = formatTime(Math.max(0, Math.floor((now - startedAt) / 1000)));

        const resting = restEndsAt !== null;
        const restDone = timers.classList.contains("rest-done");

        restAdd.disabled = !resting;
        restSkip.disabled = !resting;
        timers.classList.toggle("rest-idle", !resting && !restDone);

        // Not resting: show the chosen rest length (unless the "rest is over" message is showing)
        if (!resting) {
            if (!restDone) {
                restOutput.textContent = formatTime(Number(restLength.value));
            }
            return;
        }

        const remaining = Math.ceil((restEndsAt - now) / 1000);

        if (remaining > 0) {
            restOutput.textContent = formatTime(remaining);
        }
        else {
            finishRest();
        }
    }

    // Remember the chosen rest length for next time
    restLength.addEventListener("change", () => {
        writeStorage(localStorage, "restSeconds", restLength.value);
        tick();
    });

    restStart.addEventListener("click", () => {
        setRest(Date.now() + Number(restLength.value) * 1000);
    });

    restAdd.addEventListener("click", () => {
        setRest(restEndsAt + 15000); // Add 15 seconds
    });

    restSkip.addEventListener("click", () => {
        setRest(null);
    });

    // Logging a set starts the rest countdown (saved before the page reloads)
    const logForm = document.querySelector(".workout-log-form");

    if (logForm) {
        logForm.addEventListener("submit", () => {
            writeStorage(sessionStorage, restKey, Date.now() + Number(restLength.value) * 1000);
        });
    }

    if (restEndsAt !== null) {
        restStatus.textContent = "Resting...";
    }

    tick();
    setInterval(tick, 500); // Update twice a second
}

/* ---- Initialize JS Helpers ---- */
document.addEventListener("DOMContentLoaded", () => {
    alertFadeOut();
    dataConfirm();
    sidebarToggle();
    workoutTimers();
});