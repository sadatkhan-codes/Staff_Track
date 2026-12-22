const API = "";

const today = new Date().toLocaleDateString("en-CA");

let currentPage = "overview";
let toastTimer = null;


// ------------------------------------------
// INITIALIZATION
// ------------------------------------------

document.addEventListener("DOMContentLoaded", () => {

    document.getElementById("current-date").textContent =
        new Date().toLocaleDateString("en-IN", {
            day: "numeric",
            month: "short",
            year: "numeric"
        });

    document.getElementById("attendance-filter").value = today;
    document.getElementById("history-start").value = today;
    document.getElementById("history-end").value = today;
    document.getElementById("report-start").value = today;
    document.getElementById("report-end").value = today;

    document.querySelectorAll(".nav-btn").forEach(button => {

        button.addEventListener("click", () => {
            navigateTo(button.dataset.page);
        });

    });

    document.getElementById("staff-form").addEventListener(
        "submit",
        addStaff
    );

    loadDashboard();

    // Refresh visible dashboard data while the phone/laptop is connected
    // to the same local Wi-Fi network as the Flask server.
    setInterval(() => {
        loadDashboard();
        if (currentPage !== "overview") {
            refreshCurrentPage();
        }
    }, 5000);

});


// ------------------------------------------
// NAVIGATION
// ------------------------------------------

function navigateTo(page) {

    currentPage = page;

    document.querySelectorAll(".nav-btn").forEach(button => {
        button.classList.toggle(
            "active",
            button.dataset.page === page
        );
    });

    document.querySelectorAll(".page").forEach(section => {
        section.classList.toggle(
            "active",
            section.id === page
        );
    });

    const titles = {
        overview: ["Dashboard", "Attendance overview and daily activity"],
        staff: ["Teachers", "Manage registered teachers"],
        attendance: ["Attendance", "View date-wise attendance records"],
        history: ["Attendance History", "Search previous attendance records"],
        reports: ["Reports", "Generate and export attendance reports"],
        sync: ["Synchronisation", "Transfer ESP32 records into the database"],
        system: ["System", "Monitor application and database status"]
    };

    document.getElementById("page-title").textContent =
        titles[page][0];

    document.getElementById("page-subtitle").textContent =
        titles[page][1];

    refreshCurrentPage();

}


function refreshCurrentPage() {

    switch (currentPage) {

        case "overview":
            loadDashboard();
            break;

        case "staff":
            loadStaff();
            break;

        case "attendance":
            loadAttendance();
            break;

        case "history":
            loadHistory();
            break;

        case "system":
            loadSystem();
            break;

    }

}


// ------------------------------------------
// API HELPER
// ------------------------------------------

async function api(url, options = {}) {

    const response = await fetch(API + url, {
        headers: {
            "Content-Type": "application/json",
            ...(options.headers || {})
        },
        ...options
    });

    let data = {};

    try {
        data = await response.json();
    } catch {
        data = {};
    }

    if (!response.ok) {

        const error = new Error(
            data.error || data.message || "Request failed"
        );

        error.data = data;

        throw error;
    }

    return data;
}


// ------------------------------------------
// NOTIFICATIONS
// ------------------------------------------

function showToast(message, type = "success") {

    const toast = document.getElementById("toast");

    toast.textContent = message;
    toast.className = "toast show " + type;

    clearTimeout(toastTimer);

    toastTimer = setTimeout(() => {
        toast.className = "toast";
    }, 3500);

}


// ------------------------------------------
// HTML HELPERS
// ------------------------------------------

function escapeHTML(value) {

    return String(value ?? "").replace(/[&<>"']/g, character => {

        const entities = {
            "&": "&amp;",
            "<": "&lt;",
            ">": "&gt;",
            '"': "&quot;",
            "'": "&#039;"
        };

        return entities[character];

    });

}


function formatTime(value) {

    if (!value) return "-";

    const date = new Date(value);

    if (isNaN(date.getTime())) {
        return String(value);
    }

    return date.toLocaleTimeString("en-IN", {
        hour: "2-digit",
        minute: "2-digit",
        hour12: true
    });

}


function formatDateTime(value) {

    if (!value) return "-";

    const date = new Date(value);

    if (isNaN(date.getTime())) {
        return String(value);
    }

    return date.toLocaleString("en-IN");

}


function getArray(data, keys) {

    if (Array.isArray(data)) return data;

    for (const key of keys) {
        if (Array.isArray(data?.[key])) {
            return data[key];
        }
    }

    return [];

}


// ------------------------------------------
// DASHBOARD
// ------------------------------------------

async function loadDashboard() {

    try {

        const summary = await api("/api/dashboard/summary");

        document.getElementById("total-staff").textContent =
            summary.total_staff ?? summary.staff_count ?? 0;

        document.getElementById("active-staff").textContent =
            summary.active_staff ?? 0;

        document.getElementById("today-in").textContent =
            summary.today_in ?? summary.total_in ?? 0;

        document.getElementById("today-out").textContent =
            summary.today_out ?? summary.total_out ?? 0;

        document.getElementById("missing-count").textContent =
            summary.missing_checkouts ?? summary.missing_count ?? 0;


        const daily = await api(
            `/api/attendance/daily?date=${encodeURIComponent(today)}`
        );

        const records = getArray(daily, [
            "attendance",
            "records",
            "data"
        ]);

        renderDailyTable("dashboard-table", records);

    } catch (error) {

        console.error(error);

        document.getElementById("dashboard-table").innerHTML =
            `<tr><td colspan="5" class="empty">
                Unable to load dashboard records.
            </td></tr>`;

        showToast("Dashboard could not be loaded.", "error");

    }

}


function renderDailyTable(tableId, records) {

    const table = document.getElementById(tableId);

    if (!records.length) {

        table.innerHTML = `
            <tr>
                <td colspan="5" class="empty">
                    No attendance records found.
                </td>
            </tr>
        `;

        return;
    }

    table.innerHTML = records.map(record => {

        const staffId = record.staff_id ?? record.teacher_id ?? "-";
        const name = record.name ?? record.staff_name ?? "-";

        const inTime = record.in_time ?? record.first_in ?? record.check_in;
        const outTime = record.out_time ?? record.last_out ?? record.check_out;

        const status = record.status ??
            (inTime && !outTime ? "Missing OUT" : "Completed");

        return `
            <tr>
                <td>${escapeHTML(staffId)}</td>
                <td>${escapeHTML(name)}</td>
                <td>${escapeHTML(formatTime(inTime))}</td>
                <td>${escapeHTML(formatTime(outTime))}</td>
                <td>
                    <span class="badge ${
                        status.toLowerCase().includes("missing")
                        ? "badge-warning"
                        : "badge-success"
                    }">
                        ${escapeHTML(status)}
                    </span>
                </td>
            </tr>
        `;

    }).join("");

}


// ------------------------------------------
// TEACHER MANAGEMENT
// ------------------------------------------

async function loadStaff() {

    try {

        const data = await api("/api/staff");

        const staff = getArray(data, ["staff", "data", "records"]);

        const table = document.getElementById("staff-table");

        if (!staff.length) {

            table.innerHTML = `
                <tr>
                    <td colspan="5" class="empty">
                        No teachers registered.
                    </td>
                </tr>
            `;

            return;
        }

        table.innerHTML = staff.map(person => {

            const active =
                person.active === 1 ||
                person.active === true ||
                person.active === "1";

            return `
                <tr>

                    <td>${escapeHTML(person.staff_id)}</td>

                    <td>${escapeHTML(person.name)}</td>

                    <td>${escapeHTML(person.template_id ?? "Not assigned")}</td>

                    <td>
                        <span class="badge ${
                            active ? "badge-success" : "badge-danger"
                        }">
                            ${active ? "Active" : "Inactive"}
                        </span>
                    </td>

                    <td class="actions">

                        ${
                            active
                            ? `
                                <button class="btn-small"
                                    onclick="assignTemplate('${escapeHTML(person.staff_id)}')">
                                    Template
                                </button>

                                <button class="btn-small danger"
                                    onclick="deactivateStaff('${escapeHTML(person.staff_id)}')">
                                    Deactivate
                                </button>
                            `
                            : `<span class="muted">No actions</span>`
                        }

                    </td>

                </tr>
            `;

        }).join("");

    } catch (error) {

        console.error(error);

        showToast("Unable to load teachers.", "error");

    }

}


async function addStaff(event) {

    event.preventDefault();

    const staffId = document.getElementById("staff-id").value.trim();
    const name = document.getElementById("staff-name").value.trim();

    if (!staffId || !name) {
        showToast("Enter both teacher ID and name.", "error");
        return;
    }

    try {

        await api("/api/staff", {
            method: "POST",
            body: JSON.stringify({
                staff_id: staffId,
                name: name
            })
        });

        document.getElementById("staff-form").reset();

        document.getElementById("staff-message").textContent =
            "Teacher added successfully.";

        showToast("Teacher added successfully.");

        loadStaff();
        loadDashboard();

    } catch (error) {

        document.getElementById("staff-message").textContent =
            error.message;

        showToast(error.message, "error");

    }

}


async function deactivateStaff(staffId) {

    if (!confirm(`Deactivate teacher ${staffId}?`)) {
        return;
    }

    try {

        await api(
            `/api/staff/${encodeURIComponent(staffId)}/deactivate`,
            { method: "PUT" }
        );

        showToast("Teacher deactivated.");

        loadStaff();
        loadDashboard();

    } catch (error) {

        showToast(error.message, "error");

    }

}


async function assignTemplate(staffId) {

    const templateId = prompt(
        `Enter fingerprint template ID for ${staffId}:`
    );

    if (templateId === null || !templateId.trim()) {
        return;
    }

    try {

        await api(
            `/api/staff/${encodeURIComponent(staffId)}/template`,
            {
                method: "PUT",
                body: JSON.stringify({
                    template_id: templateId.trim()
                })
            }
        );

        showToast("Fingerprint template assigned.");

        loadStaff();

    } catch (error) {

        showToast(error.message, "error");

    }

}


// ------------------------------------------
// DAILY ATTENDANCE
// ------------------------------------------

async function loadAttendance() {

    const selectedDate =
        document.getElementById("attendance-filter").value || today;

    try {

        const data = await api(
            `/api/attendance/daily?date=${encodeURIComponent(selectedDate)}`
        );

        const records = getArray(data, [
            "attendance",
            "records",
            "data"
        ]);

        renderDailyTable("attendance-table", records);

        await loadMissing(selectedDate);

    } catch (error) {

        console.error(error);

        showToast("Unable to load attendance.", "error");

    }

}


async function loadMissing(selectedDate) {

    try {

        const data = await api(
            `/api/attendance/missing-checkouts?date=${encodeURIComponent(selectedDate)}`
        );

        const records = getArray(data, [
            "missing_checkouts",
            "records",
            "attendance",
            "data"
        ]);

        const table = document.getElementById("missing-table");

        if (!records.length) {

            table.innerHTML = `
                <tr>
                    <td colspan="4" class="empty">
                        No missing check-outs found.
                    </td>
                </tr>
            `;

            return;
        }

        table.innerHTML = records.map(record => {

            return `
                <tr>
                    <td>${escapeHTML(record.staff_id ?? "-")}</td>
                    <td>${escapeHTML(record.name ?? record.staff_name ?? "-")}</td>
                    <td>${escapeHTML(formatTime(record.in_time ?? record.first_in))}</td>
                    <td>
                        <span class="badge badge-warning">
                            Missing OUT
                        </span>
                    </td>
                </tr>
            `;

        }).join("");

    } catch (error) {

        console.error(error);

        document.getElementById("missing-table").innerHTML =
            `<tr><td colspan="4" class="empty">
                Unable to load missing check-outs.
            </td></tr>`;

    }

}


// ------------------------------------------
// ATTENDANCE HISTORY
// ------------------------------------------

async function loadHistory() {

    const start = document.getElementById("history-start").value;
    const end = document.getElementById("history-end").value;
    const staffId = document.getElementById("history-staff").value.trim();

    const params = new URLSearchParams();

    if (start) params.set("start_date", start);
    if (end) params.set("end_date", end);
    if (staffId) params.set("staff_id", staffId);

    try {

        const data = await api(
            `/api/attendance/history?${params.toString()}`
        );

        const records = getArray(data, [
            "attendance",
            "events",
            "history",
            "records",
            "data"
        ]);

        const table = document.getElementById("history-table");

        if (!records.length) {

            table.innerHTML = `
                <tr>
                    <td colspan="5" class="empty">
                        No history records found.
                    </td>
                </tr>
            `;

            return;
        }

        table.innerHTML = records.map(record => {

            return `
                <tr>

                    <td>${escapeHTML(record.event_id ?? "-")}</td>

                    <td>${escapeHTML(record.staff_id ?? "-")}</td>

                    <td>
                        <span class="badge ${
                            record.event_type === "IN"
                            ? "badge-success"
                            : "badge-warning"
                        }">
                            ${escapeHTML(record.event_type ?? "-")}
                        </span>
                    </td>

                    <td>${escapeHTML(formatDateTime(
                        record.timestamp_local ?? record.timestamp
                    ))}</td>

                    <td>${escapeHTML(record.device_id ?? "-")}</td>

                </tr>
            `;

        }).join("");

    } catch (error) {

        console.error(error);

        document.getElementById("history-table").innerHTML =
            `<tr><td colspan="5" class="empty">
                History could not be loaded. Check the history API.
            </td></tr>`;

        showToast(error.message, "error");

    }

}


// ------------------------------------------
// CSV REPORT
// ------------------------------------------

function downloadReport() {

    const start = document.getElementById("report-start").value;
    const end = document.getElementById("report-end").value;
    const staffId = document.getElementById("report-staff").value.trim();

    if (!start || !end) {
        showToast("Select both report dates.", "error");
        return;
    }

    if (start > end) {
        showToast("Start date cannot be after end date.", "error");
        return;
    }

    const params = new URLSearchParams({
        start_date: start,
        end_date: end
    });

    if (staffId) {
        params.set("staff_id", staffId);
    }

    window.location.href =
        `/api/reports/attendance.csv?${params.toString()}`;

}


// ------------------------------------------
// PRINT / SAVE PDF
// ------------------------------------------

async function printReport() {

    const start = document.getElementById("report-start").value;
    const end = document.getElementById("report-end").value;
    const staffId = document.getElementById("report-staff").value.trim();

    if (!start || !end || start > end) {
        showToast("Please select a valid date range.", "error");
        return;
    }

    const params = new URLSearchParams({
        start_date: start,
        end_date: end
    });

    if (staffId) {
        params.set("staff_id", staffId);
    }

    try {

        const data = await api(
            `/api/attendance/history?${params.toString()}`
        );

        const records = getArray(data, [
            "attendance",
            "events",
            "history",
            "records",
            "data"
        ]);

        if (!records.length) {
            showToast("No records available for this report.", "error");
            return;
        }

        const rows = records.map(record => `
            <tr>
                <td>${escapeHTML(record.event_id ?? "-")}</td>
                <td>${escapeHTML(record.staff_id ?? "-")}</td>
                <td>${escapeHTML(record.name ?? record.staff_name ?? "-")}</td>
                <td>${escapeHTML(record.event_type ?? "-")}</td>
                <td>${escapeHTML(formatDateTime(
                    record.timestamp_local ?? record.timestamp
                ))}</td>
            </tr>
        `).join("");

        const reportWindow = window.open("", "_blank");

        if (!reportWindow) {
            showToast("Allow pop-ups to print the report.", "error");
            return;
        }

        reportWindow.document.write(`
            <!DOCTYPE html>
            <html>
            <head>
                <title>STAFF_TRACK Attendance Report</title>

                <style>
                    body {
                        font-family: Arial, sans-serif;
                        padding: 30px;
                        color: #222;
                    }

                    h1 {
                        color: #174ea6;
                        margin-bottom: 5px;
                    }

                    .subtitle {
                        color: #666;
                        margin-bottom: 25px;
                    }

                    table {
                        width: 100%;
                        border-collapse: collapse;
                        margin-top: 20px;
                    }

                    th, td {
                        border: 1px solid #ddd;
                        padding: 10px;
                        text-align: left;
                        font-size: 12px;
                    }

                    th {
                        background: #edf3ff;
                    }

                    @media print {
                        button {
                            display: none;
                        }
                    }
                </style>
            </head>

            <body>

                <h1>STAFF_TRACK</h1>

                <div class="subtitle">
                    Eden Pre-Primary School<br>
                    Attendance Report: ${escapeHTML(start)} to ${escapeHTML(end)}
                    <br>
                    Generated: ${escapeHTML(new Date().toLocaleString("en-IN"))}
                </div>

                <button onclick="window.print()">
                    Print / Save as PDF
                </button>

                <p>Total Records: ${records.length}</p>

                <table>
                    <thead>
                        <tr>
                            <th>Event ID</th>
                            <th>Teacher ID</th>
                            <th>Teacher Name</th>
                            <th>Event</th>
                            <th>Date & Time</th>
                        </tr>
                    </thead>

                    <tbody>${rows}</tbody>
                </table>

            </body>
            </html>
        `);

        reportWindow.document.close();

        showToast("Report generated.");

    } catch (error) {

        console.error(error);

        showToast(
            "Could not generate PDF report: " + error.message,
            "error"
        );

    }

}


// ------------------------------------------
// ESP32 SYNCHRONISATION
// ------------------------------------------

async function synchronizeAttendance() {

    const button = document.getElementById("sync-button");
    const status = document.getElementById("sync-status");
    const results = document.getElementById("sync-results");

    if (!confirm(
        "Start synchronisation with the ESP32?\n\n" +
        "Make sure the Arduino Serial Monitor is closed."
    )) {
        return;
    }

    button.disabled = true;
    button.textContent = "⟳ Synchronising...";

    status.textContent = "Connecting to ESP32...";
    status.className = "sync-status loading";

    results.textContent =
        "Waiting for the ESP32 and database response...";

    try {

        const data = await api("/api/sync", {
            method: "POST"
        });

        status.textContent =
            data.message || "Synchronisation completed.";

        status.className = "sync-status success";

        results.textContent =
            data.output || "Synchronisation completed.";

        if (data.errors) {
            results.textContent += "\n\nERRORS:\n" + data.errors;
        }

        showToast("Synchronisation completed successfully.");

        await loadDashboard();
        await loadStaff();

    } catch (error) {

        const data = error.data || {};

        status.textContent =
            "Synchronisation failed: " + error.message;

        status.className = "sync-status error";

        results.textContent =
            data.output || error.message;

        if (data.errors) {
            results.textContent += "\n\nERRORS:\n" + data.errors;
        }

        showToast("Synchronisation failed.", "error");

    } finally {

        button.disabled = false;
        button.textContent = "⟳ Synchronise Attendance";

    }

}


// ------------------------------------------
// SYSTEM STATUS
// ------------------------------------------

async function loadSystem() {

    try {

        const health = await api("/api/health");
        const database = await api("/api/database");

        document.getElementById("backend-status").textContent =
            health.status === "ok" || health.success
            ? "ONLINE"
            : "CONNECTED";

        document.getElementById("database-status").textContent =
            database.database || "CONNECTED";

        document.getElementById("system-staff").textContent =
            database.staff_count ?? 0;

        document.getElementById("system-events").textContent =
            database.attendance_count ?? 0;

    } catch (error) {

        document.getElementById("backend-status").textContent =
            "OFFLINE";

        document.getElementById("database-status").textContent =
            "UNKNOWN";

        showToast("Unable to check system status.", "error");

    }

}
