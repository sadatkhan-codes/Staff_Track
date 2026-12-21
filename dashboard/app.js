const API = "";

const today = new Date().toLocaleDateString("en-CA");

document.getElementById("current-date").textContent =
    new Date().toLocaleDateString("en-IN", {
        day: "numeric",
        month: "long",
        year: "numeric"
    });

document.getElementById("attendance-filter").value = today;


// ==========================================
// NAVIGATION
// ==========================================

document.querySelectorAll(".nav-btn").forEach(button => {

    button.addEventListener("click", () => {

        document.querySelectorAll(".nav-btn").forEach(btn =>
            btn.classList.remove("active")
        );

        document.querySelectorAll(".page").forEach(page =>
            page.classList.remove("active")
        );

        button.classList.add("active");

        const section = button.dataset.section;

        document.getElementById(section).classList.add("active");

        document.getElementById("page-title").textContent =
            button.textContent;

        if (section === "staff") loadStaff();

        if (section === "attendance") {
            loadAttendance();
        }

        if (section === "system") loadSystem();
    });

});


// ==========================================
// API HELPER
// ==========================================

async function api(url, options = {}) {

    const response = await fetch(API + url, options);

    const data = await response.json().catch(() => ({}));

    if (!response.ok) {
        throw new Error(data.error || "Request failed");
    }

    return data;
}


// ==========================================
// TOAST
// ==========================================

function showToast(message) {

    const toast = document.getElementById("toast");

    toast.textContent = message;
    toast.style.display = "block";

    setTimeout(() => {
        toast.style.display = "none";
    }, 3000);
}


// ==========================================
// DASHBOARD OVERVIEW
// ==========================================

async function loadDashboard() {

    try {

        const data = await api("/api/dashboard/summary");

        document.getElementById("total-staff").textContent =
            data.total_staff;

        document.getElementById("active-staff").textContent =
            data.active_staff;

        document.getElementById("today-in").textContent =
            data.today_in;

        document.getElementById("today-out").textContent =
            data.today_out;

        document.getElementById("missing-count").textContent =
            data.missing_checkouts;

        document.getElementById("attendance-date").textContent =
            data.date;

        const attendance = await api(
            `/api/attendance/daily?date=${today}`
        );

        const tbody = document.getElementById("overview-table");

        tbody.innerHTML = "";

        attendance.attendance.forEach(record => {

            tbody.innerHTML += `
                <tr>
                    <td>${escapeHTML(record.staff_id)}</td>
                    <td>${escapeHTML(record.name)}</td>
                    <td>${escapeHTML(record.event_type)}</td>
                    <td>${escapeHTML(record.timestamp_local)}</td>
                    <td>${escapeHTML(record.device_id || "-")}</td>
                </tr>
            `;

        });

        if (!attendance.attendance.length) {
            tbody.innerHTML =
                `<tr><td colspan="5">No attendance records today.</td></tr>`;
        }

    } catch (error) {
        showToast(error.message);
    }

}


// ==========================================
// STAFF DIRECTORY
// ==========================================

async function loadStaff() {

    try {

        const data = await api("/api/staff");

        const tbody = document.getElementById("staff-table");

        tbody.innerHTML = "";

        data.staff.forEach(person => {

            const status = person.active
                ? `<span class="badge active">Active</span>`
                : `<span class="badge inactive">Inactive</span>`;

            const actions = person.active
                ? `
                    <button class="action-btn"
                        onclick="assignTemplate('${escapeJS(person.staff_id)}')">
                        Template
                    </button>

                    <button class="action-btn danger"
                        onclick="deactivateStaff('${escapeJS(person.staff_id)}')">
                        Deactivate
                    </button>
                `
                : "-";

            tbody.innerHTML += `
                <tr>
                    <td>${escapeHTML(person.staff_id)}</td>
                    <td>${escapeHTML(person.name)}</td>
                    <td>${status}</td>
                    <td>${person.template_id ?? "-"}</td>
                    <td>${actions}</td>
                </tr>
            `;

        });

        if (!data.staff.length) {
            tbody.innerHTML =
                `<tr><td colspan="5">No teachers found.</td></tr>`;
        }

    } catch (error) {
        showToast(error.message);
    }

}


// ==========================================
// ADD STAFF
// ==========================================

document.getElementById("staff-form").addEventListener(
    "submit",
    async event => {

        event.preventDefault();

        const staff_id =
            document.getElementById("staff-id").value.trim();

        const name =
            document.getElementById("staff-name").value.trim();

        try {

            await api("/api/staff", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    staff_id,
                    name
                })
            });

            document.getElementById("staff-message").textContent =
                "Teacher added successfully.";

            document.getElementById("staff-form").reset();

            loadStaff();
            loadDashboard();

        } catch (error) {
            document.getElementById("staff-message").textContent =
                error.message;
        }

    }
);


// ==========================================
// DEACTIVATE STAFF
// ==========================================

async function deactivateStaff(staffId) {

    if (!confirm(`Deactivate teacher ${staffId}?`)) return;

    try {

        await api(`/api/staff/${encodeURIComponent(staffId)}/deactivate`, {
            method: "PUT"
        });

        showToast("Teacher deactivated.");

        loadStaff();
        loadDashboard();

    } catch (error) {
        showToast(error.message);
    }

}


// ==========================================
// ASSIGN TEMPLATE
// ==========================================

async function assignTemplate(staffId) {

    const input = prompt(
        `Enter fingerprint template ID for ${staffId}:`
    );

    if (input === null) return;

    const templateId = Number(input);

    if (
        !Number.isSafeInteger(templateId) ||
        templateId < 0
    ) {
        showToast("Enter a valid non-negative integer.");
        return;
    }

    try {

        await api(`/api/staff/${encodeURIComponent(staffId)}/template`, {
            method: "PUT",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                template_id: templateId
            })
        });

        showToast("Template assigned successfully.");

        loadStaff();

    } catch (error) {
        showToast(error.message);
    }

}


// ==========================================
// DAILY ATTENDANCE
// ==========================================

async function loadAttendance() {

    const selectedDate =
        document.getElementById("attendance-filter").value;

    if (!selectedDate) {
        showToast("Select a date first.");
        return;
    }

    try {

        const data = await api(
            `/api/attendance/daily?date=${encodeURIComponent(selectedDate)}`
        );

        const tbody = document.getElementById("attendance-table");

        tbody.innerHTML = "";

        data.attendance.forEach(record => {

            tbody.innerHTML += `
                <tr>
                    <td>${escapeHTML(record.staff_id)}</td>
                    <td>${escapeHTML(record.name)}</td>
                    <td>${escapeHTML(record.event_type)}</td>
                    <td>${escapeHTML(record.timestamp_local)}</td>
                    <td>${escapeHTML(record.device_id || "-")}</td>
                    <td>${escapeHTML(record.sync_status || "-")}</td>
                </tr>
            `;

        });

        if (!data.attendance.length) {
            tbody.innerHTML =
                `<tr><td colspan="6">No records found.</td></tr>`;
        }

        loadMissing(selectedDate);

    } catch (error) {
        showToast(error.message);
    }

}


// ==========================================
// MISSING CHECKOUTS
// ==========================================

async function loadMissing(selectedDate) {

    try {

        const data = await api(
            `/api/attendance/missing-checkouts?date=${encodeURIComponent(selectedDate)}`
        );

        const tbody = document.getElementById("missing-table");

        tbody.innerHTML = "";

        data.missing_checkouts.forEach(record => {

            tbody.innerHTML += `
                <tr>
                    <td>${escapeHTML(record.staff_id)}</td>
                    <td>${escapeHTML(record.name)}</td>
                    <td>${escapeHTML(record.event_type)}</td>
                    <td>${escapeHTML(record.timestamp_local)}</td>
                </tr>
            `;

        });

        if (!data.total) {
            tbody.innerHTML =
                `<tr><td colspan="4">No missing check-outs found.</td></tr>`;
        }

    } catch (error) {
        showToast(error.message);
    }

}


// ==========================================
// CSV REPORT DOWNLOAD
// ==========================================

function downloadReport() {

    const start =
        document.getElementById("report-start").value;

    const end =
        document.getElementById("report-end").value;

    const staff =
        document.getElementById("report-staff").value.trim();

    if (start && end && start > end) {
        showToast("Start date cannot be after end date.");
        return;
    }

    const params = new URLSearchParams();

    if (start) params.set("start_date", start);
    if (end) params.set("end_date", end);
    if (staff) params.set("staff_id", staff);

    window.location.href =
        `/api/reports/attendance.csv?${params.toString()}`;

}


// ==========================================
// SYSTEM STATUS
// ==========================================

async function loadSystem() {

    try {

        const health = await api("/api/health");
        const database = await api("/api/database");

        document.getElementById("backend-status").textContent =
            health.status;

        document.getElementById("database-status").textContent =
            database.database;

        document.getElementById("system-staff").textContent =
            database.staff_count;

        document.getElementById("system-events").textContent =
            database.attendance_count;

    } catch (error) {

        document.getElementById("backend-status").textContent =
            "ERROR";

        document.getElementById("database-status").textContent =
            "ERROR";

    }

}


// ==========================================
// BASIC HTML ESCAPING
// ==========================================

function escapeHTML(value) {

    return String(value ?? "").replace(/[&<>"']/g, char => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
    })[char]);

}

function escapeJS(value) {
    return String(value ?? "").replace(/\\/g, "\\\\").replace(/'/g, "\\'");
}


// ==========================================
// INITIALIZE
// ==========================================

async function initializeDashboard() {

    await loadDashboard();

    setInterval(loadDashboard, 30000);

}

initializeDashboard();