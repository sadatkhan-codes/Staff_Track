
"use strict";

// ==========================================
// STAFF_TRACK FRONTEND
// Connected to the existing Flask API.
// ==========================================

const API = "";
const $ = (id) => document.getElementById(id);

const PAGE_INFO = {
    overview: {
        title: "Overview",
        subtitle: "Monitor staff attendance and system activity."
    },
    staff: {
        title: "Staff Management",
        subtitle: "Manage registered staff members."
    },
    attendance: {
        title: "Daily Attendance",
        subtitle: "Review attendance sessions and missing checkouts."
    },
    history: {
        title: "Attendance History",
        subtitle: "Search individual attendance events."
    },
    reports: {
        title: "Reports",
        subtitle: "Export attendance records."
    },
    sync: {
        title: "USB Synchronization",
        subtitle: "Transfer attendance events from the ESP32 kiosk."
    },
    system: {
        title: "System Status",
        subtitle: "Check the local backend and database."
    }
};

let currentPage = "overview";
let toastTimer = null;
let staffCache = [];
let syncRunning = false;

const today = getLocalDate();


// ==========================================
// INITIALIZATION
// ==========================================

document.addEventListener("DOMContentLoaded", () => {
    $("current-date").textContent = new Date().toLocaleDateString(
        "en-IN",
        {
            weekday: "short",
            day: "numeric",
            month: "short",
            year: "numeric"
        }
    );

    $("attendance-filter").value = today;
    $("history-start").value = today;
    $("history-end").value = today;
    $("report-start").value = today;
    $("report-end").value = today;

    document.querySelectorAll(".nav-btn[data-page]").forEach(button => {
        button.addEventListener("click", () => {
            navigateTo(button.dataset.page);
        });
    });

    document.querySelectorAll("[data-goto]").forEach(button => {
        button.addEventListener("click", () => {
            navigateTo(button.dataset.goto);
        });
    });

    $("refresh-button").addEventListener("click", refreshCurrentPage);
    $("staff-refresh").addEventListener("click", loadStaff);
    $("system-refresh").addEventListener("click", loadSystem);
    $("attendance-search").addEventListener("click", loadAttendance);
    $("history-search").addEventListener("click", loadHistory);
    $("download-report").addEventListener("click", downloadReport);
    $("sync-button").addEventListener("click", synchronizeAttendance);

    $("staff-form").addEventListener("submit", addStaff);

    loadDashboard();
    loadStaff().catch(() => {});

    // Refresh the current view periodically without repeatedly
    // launching the USB synchronization process.
    setInterval(() => {
        if (currentPage === "overview") {
            loadDashboard();
        } else if (currentPage === "system") {
            loadSystem();
        }
    }, 30000);
});


// ==========================================
// API HELPER
// ==========================================

async function api(path, options = {}) {
    const response = await fetch(API + path, {
        ...options,
        headers: {
            ...(options.body ? { "Content-Type": "application/json" } : {}),
            ...(options.headers || {})
        }
    });

    const contentType = response.headers.get("content-type") || "";

    if (contentType.includes("application/json")) {
        const data = await response.json();

        if (!response.ok) {
            throw new Error(
                data.error || data.message || `Request failed (${response.status})`
            );
        }

        return data;
    }

    if (!response.ok) {
        throw new Error(`Request failed (${response.status})`);
    }

    return response;
}

function getLocalDate() {
    const now = new Date();
    const year = now.getFullYear();
    const month = String(now.getMonth() + 1).padStart(2, "0");
    const day = String(now.getDate()).padStart(2, "0");

    return `${year}-${month}-${day}`;
}

function queryString(values) {
    const params = new URLSearchParams();

    Object.entries(values).forEach(([key, value]) => {
        if (value !== undefined && value !== null && value !== "") {
            params.set(key, value);
        }
    });

    return params.toString();
}


// ==========================================
// NAVIGATION
// ==========================================

function navigateTo(page) {
    if (!PAGE_INFO[page]) return;

    currentPage = page;

    document.querySelectorAll(".nav-btn[data-page]").forEach(button => {
        button.classList.toggle(
            "active",
            button.dataset.page === page
        );
    });

    document.querySelectorAll(".page").forEach(section => {
        section.classList.toggle("active", section.id === page);
    });

    $("page-title").textContent = PAGE_INFO[page].title;
    $("page-subtitle").textContent = PAGE_INFO[page].subtitle;

    refreshCurrentPage();
}

function refreshCurrentPage() {
    const actions = {
        overview: loadDashboard,
        staff: loadStaff,
        attendance: loadAttendance,
        history: loadHistory,
        reports: loadStaff,
        sync: () => Promise.resolve(),
        system: loadSystem
    };

    const action = actions[currentPage];

    if (action) {
        Promise.resolve(action()).catch(error => {
            showToast(error.message, true);
        });
    }
}


// ==========================================
// GENERAL HELPERS
// ==========================================

function showToast(message, isError = false) {
    const toast = $("toast");

    toast.textContent = message;
    toast.className = isError ? "toast show error" : "toast show";

    clearTimeout(toastTimer);

    toastTimer = setTimeout(() => {
        toast.className = "toast";
    }, 3500);
}

function escapeHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, character => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#039;"
    })[character]);
}

function formatTime(value) {
    if (!value) return "—";

    const parsed = new Date(value);

    if (Number.isNaN(parsed.getTime())) {
        return escapeHTML(value);
    }

    return parsed.toLocaleTimeString("en-IN", {
        hour: "2-digit",
        minute: "2-digit",
        hour12: true
    });
}

function formatDateTime(value) {
    if (!value) return "—";

    const parsed = new Date(value);

    if (Number.isNaN(parsed.getTime())) {
        return escapeHTML(value);
    }

    return parsed.toLocaleString("en-IN", {
        day: "2-digit",
        month: "short",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
        hour12: true
    });
}

function formatDuration(minutes) {
    const value = Number(minutes) || 0;
    const hours = Math.floor(value / 60);
    const remaining = value % 60;

    return `${hours}h ${remaining}m`;
}

function statusPill(status) {
    const value = String(status || "").toLowerCase();

    if (value === "inside" || value === "active" || value === "synced") {
        return `<span class="pill pill-success">${escapeHTML(status)}</span>`;
    }

    if (value === "missed out" || value === "inactive" || value === "rejected") {
        return `<span class="pill pill-danger">${escapeHTML(status)}</span>`;
    }

    if (value === "completed") {
        return `<span class="pill pill-success">Completed</span>`;
    }

    if (value === "pending") {
        return `<span class="pill pill-warning">Pending</span>`;
    }

    return `<span class="pill pill-neutral">${escapeHTML(status || "Unknown")}</span>`;
}

function setTableMessage(id, columns, message) {
    $(id).innerHTML = `
        <tr>
            <td colspan="${columns}" class="empty-cell">
                ${escapeHTML(message)}
            </td>
        </tr>
    `;
}


// ==========================================
// OVERVIEW
// ==========================================

async function loadDashboard() {
    try {
        const [summary, daily] = await Promise.all([
            api("/api/dashboard/summary"),
            api(`/api/attendance/daily?date=${encodeURIComponent(today)}`)
        ]);

        $("total-staff").textContent = summary.total_staff ?? 0;
        $("active-staff").textContent = summary.active_staff ?? 0;
        $("today-in").textContent = summary.today_in ?? 0;
        $("today-out").textContent = summary.today_out ?? 0;
        $("missing-count").textContent = summary.missing_checkouts ?? 0;

        renderAttendanceTable(
            "overview-table",
            daily.attendance || [],
            5,
            true
        );

    } catch (error) {
        setTableMessage("overview-table", 5, "Unable to load attendance.");
        showToast(error.message, true);
    }
}

function renderAttendanceTable(targetId, records, columns, overview = false) {
    if (!records.length) {
        setTableMessage(targetId, columns, "No attendance records for this date.");
        return;
    }

    $(targetId).innerHTML = records.map(record => {
        const status = record.status || "Unknown";

        if (overview) {
            return `
                <tr>
                    <td>${escapeHTML(record.staff_id)}</td>
                    <td>${escapeHTML(record.name)}</td>
                    <td>${formatTime(record.in_time)}</td>
                    <td>${formatTime(record.out_time)}</td>
                    <td>${statusPill(status)}</td>
                </tr>
            `;
        }

        return `
            <tr>
                <td>${escapeHTML(record.staff_id)}</td>
                <td>${escapeHTML(record.name)}</td>
                <td>${formatTime(record.in_time)}</td>
                <td>${formatTime(record.out_time)}</td>
                <td>${formatDuration(record.worked_minutes)}</td>
                <td>${statusPill(status)}</td>
            </tr>
        `;
    }).join("");
}


// ==========================================
// STAFF MANAGEMENT
// ==========================================

async function loadStaff() {
    const data = await api("/api/staff");

    staffCache = data.staff || [];

    $("staff-count-label").textContent =
        `${data.total ?? staffCache.length} staff records`;

    renderStaffTable();
    populateStaffFilters();
}

function renderStaffTable() {
    if (!staffCache.length) {
        setTableMessage("staff-table", 5, "No staff records found.");
        return;
    }

    $("staff-table").innerHTML = staffCache.map(person => {
        const active = Number(person.active) === 1;
        const status = active ? "Active" : "Inactive";

        const action = active
            ? `<button class="action-button danger"
                       data-action="deactivate"
                       data-id="${escapeHTML(person.staff_id)}">
                    Deactivate
               </button>`
            : `<button class="action-button"
                       data-action="reactivate"
                       data-id="${escapeHTML(person.staff_id)}">
                    Reactivate
               </button>`;

        return `
            <tr>
                <td>${escapeHTML(person.staff_id)}</td>
                <td>${escapeHTML(person.name)}</td>
                <td>${statusPill(status)}</td>
                <td>${person.template_id == null
                    ? '<span class="pill pill-neutral">Not linked</span>'
                    : escapeHTML(person.template_id)}</td>
                <td><div class="action-group">${action}</div></td>
            </tr>
        `;
    }).join("");

    $("staff-table").querySelectorAll("[data-action]").forEach(button => {
        button.addEventListener("click", () => {
            const action = button.dataset.action;
            const staffId = button.dataset.id;

            if (action === "deactivate") {
                changeStaffStatus(staffId, "deactivate");
            } else {
                changeStaffStatus(staffId, "reactivate");
            }
        });
    });
}

async function addStaff(event) {
    event.preventDefault();

    const staffId = $("staff-id").value.trim();
    const name = $("staff-name").value.trim();
    const message = $("staff-message");

    message.textContent = "";
    message.className = "form-message";

    if (!staffId || !name) {
        message.textContent = "Enter both a Staff ID and a name.";
        message.classList.add("error");
        return;
    }

    try {
        const result = await api("/api/staff", {
            method: "POST",
            body: JSON.stringify({
                staff_id: staffId,
                name: name
            })
        });

        message.textContent = result.message || "Staff member added.";
        message.classList.add("success");

        $("staff-form").reset();

        await loadStaff();
        showToast("Staff member added successfully.");

    } catch (error) {
        message.textContent = error.message;
        message.classList.add("error");
    }
}

async function changeStaffStatus(staffId, action) {
    const label = action === "deactivate" ? "deactivate" : "reactivate";

    if (!confirm(`Are you sure you want to ${label} ${staffId}?`)) {
        return;
    }

    try {
        const result = await api(
            `/api/staff/${encodeURIComponent(staffId)}/${action}`,
            { method: "PUT" }
        );

        showToast(result.message || "Staff status updated.");
        await loadStaff();

    } catch (error) {
        showToast(error.message, true);
    }
}

function populateStaffFilters() {
    const selects = [
        $("history-staff"),
        $("report-staff")
    ];

    selects.forEach(select => {
        const previous = select.value;

        select.innerHTML = '<option value="">All staff</option>';

        staffCache.forEach(person => {
            const option = document.createElement("option");
            option.value = person.staff_id;
            option.textContent = `${person.staff_id} — ${person.name}`;
            select.appendChild(option);
        });

        select.value = previous;
    });
}


// ==========================================
// DAILY ATTENDANCE
// ==========================================

async function loadAttendance() {
    const selectedDate = $("attendance-filter").value || today;

    try {
        const [daily, missing] = await Promise.all([
            api(`/api/attendance/daily?date=${encodeURIComponent(selectedDate)}`),
            api(`/api/attendance/missing-checkouts?date=${encodeURIComponent(selectedDate)}`)
        ]);

        renderAttendanceTable(
            "attendance-table",
            daily.attendance || [],
            6,
            false
        );

        renderMissingTable(missing.missing_checkouts || []);

        $("missing-total").textContent =
            `${missing.total ?? 0} records`;

    } catch (error) {
        setTableMessage("attendance-table", 6, error.message);
        setTableMessage("missing-table", 4, "Unable to load missing checkouts.");
        showToast(error.message, true);
    }
}

function renderMissingTable(records) {
    if (!records.length) {
        setTableMessage("missing-table", 4, "No missing checkouts for this date.");
        return;
    }

    $("missing-table").innerHTML = records.map(record => `
        <tr>
            <td>${escapeHTML(record.staff_id)}</td>
            <td>${escapeHTML(record.name)}</td>
            <td>${formatTime(record.in_time)}</td>
            <td>${statusPill(record.status)}</td>
        </tr>
    `).join("");
}


// ==========================================
// ATTENDANCE HISTORY
// ==========================================

async function loadHistory() {
    const startDate = $("history-start").value;
    const endDate = $("history-end").value;
    const staffId = $("history-staff").value;

    if (startDate && endDate && startDate > endDate) {
        showToast("Start date cannot be after end date.", true);
        return;
    }

    const query = queryString({
        start_date: startDate,
        end_date: endDate,
        staff_id: staffId
    });

    try {
        const data = await api(
            `/api/attendance/history${query ? "?" + query : ""}`
        );

        const records = data.attendance || [];

        $("history-count").textContent =
            `${data.total_events ?? records.length} events found`;

        if (!records.length) {
            setTableMessage("history-table", 7, "No matching attendance events.");
            return;
        }

        $("history-table").innerHTML = records.map(event => `
            <tr>
                <td>${escapeHTML(event.event_id)}</td>
                <td>${escapeHTML(event.staff_id)}</td>
                <td>${escapeHTML(event.name)}</td>
                <td>${event.event_type === "IN"
                    ? '<span class="pill pill-success">IN</span>'
                    : '<span class="pill pill-warning">OUT</span>'}</td>
                <td>${formatDateTime(event.timestamp_local)}</td>
                <td>${escapeHTML(event.device_id)}</td>
                <td>${statusPill(event.sync_status)}</td>
            </tr>
        `).join("");

    } catch (error) {
        setTableMessage("history-table", 7, error.message);
        showToast(error.message, true);
    }
}


// ==========================================
// CSV REPORT
// ==========================================

function downloadReport() {
    const startDate = $("report-start").value;
    const endDate = $("report-end").value;
    const staffId = $("report-staff").value;

    if (startDate && endDate && startDate > endDate) {
        showToast("Start date cannot be after end date.", true);
        return;
    }

    const query = queryString({
        start_date: startDate,
        end_date: endDate,
        staff_id: staffId
    });

    window.location.href =
        `/api/reports/attendance.csv${query ? "?" + query : ""}`;
}


// ==========================================
// USB SYNCHRONIZATION
// ==========================================

async function synchronizeAttendance() {
    if (syncRunning) return;

    if (!confirm(
        "Start USB synchronization now?\n\nMake sure the ESP32 is connected to this computer."
    )) {
        return;
    }

    syncRunning = true;

    const button = $("sync-button");
    const status = $("sync-status");
    const output = $("sync-output");

    button.disabled = true;
    button.textContent = "Synchronizing...";
    status.textContent = "USB synchronization is running. Please wait.";
    status.className = "sync-status";
    output.textContent = "Starting synchronization...\n";

    try {
        const result = await api("/api/sync", {
            method: "POST"
        });

        output.textContent = [
            result.output || "No console output returned.",
            result.errors ? "\nERRORS:\n" + result.errors : ""
        ].join("");

        if (result.success) {
            status.textContent = result.message || "Synchronization completed.";
            status.className = "sync-status success";
            showToast("Synchronization completed.");
            await loadDashboard();
            await loadSystem();
        } else {
            status.textContent = result.message || "Synchronization failed.";
            status.className = "sync-status error";
            showToast("Synchronization failed.", true);
        }

    } catch (error) {
        status.textContent = error.message;
        status.className = "sync-status error";
        output.textContent += "\n" + error.message;
        showToast(error.message, true);

    } finally {
        syncRunning = false;
        button.disabled = false;
        button.textContent = "⇄ Start synchronization";
    }
}


// ==========================================
// SYSTEM STATUS
// ==========================================

async function loadSystem() {
    try {
        const [health, database] = await Promise.all([
            api("/api/health"),
            api("/api/database")
        ]);

        const backendOK = health.status === "OK";
        const databaseOK = database.database === "CONNECTED";

        $("backend-status").textContent =
            backendOK ? "Operational" : "Unavailable";

        $("database-status").textContent =
            databaseOK ? "Connected" : "Unavailable";

        $("backend-dot").className =
            backendOK ? "status-dot online" : "status-dot offline";

        $("database-dot").className =
            databaseOK ? "status-dot online" : "status-dot offline";

        $("system-staff").textContent = database.staff_count ?? "—";
        $("system-events").textContent = database.attendance_count ?? "—";

        $("system-integrity").textContent =
            database.integrity ? "Passed" : "Check required";

    } catch (error) {
        $("backend-status").textContent = "Unavailable";
        $("database-status").textContent = "Unavailable";

        $("backend-dot").className = "status-dot offline";
        $("database-dot").className = "status-dot offline";

        $("system-integrity").textContent = "Unavailable";

        showToast(error.message, true);
    }
}
